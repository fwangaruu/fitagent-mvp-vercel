"""Import workouts from a Hevy CSV export (works on the free Hevy plan, no API key needed).

The result matches the shape returned by the Hevy API, so every analytics module
(analyzer, progression tracker, report engine) works on it unchanged.
"""
import csv
import hashlib
import io
from datetime import datetime

LB_TO_KG = 0.45359237
MILE_TO_KM = 1.609344
CSV_ID_PREFIX = "csv-"
MAX_CSV_BYTES = 4_000_000

_TIME_FORMATS = (
    "%d %b %Y, %H:%M",
    "%d %B %Y, %H:%M",
    "%b %d, %Y, %I:%M %p",
    "%b %d, %Y, %H:%M",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%dT%H:%M:%SZ",
    "%Y-%m-%dT%H:%M:%S.%fZ",
)


def _parse_time(value, row_number, column):
    value = (value or "").strip()
    if not value:
        return None
    for fmt in _TIME_FORMATS:
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.replace(tzinfo=None)
    except ValueError:
        raise ValueError(f"Row {row_number}: could not read {column} '{value}'.")


def _number(value):
    value = (value or "").strip().replace(",", "")
    if not value:
        return None
    try:
        return float(value)
    except ValueError:
        return None


def _normalize_header(name):
    return (name or "").strip().lstrip("\ufeff").lower().replace(" ", "_")


def parse_hevy_csv(text):
    """Return a list of Hevy-API-shaped workout dicts parsed from a Hevy CSV export."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("The file is empty.")
    if len(text.encode("utf-8", "ignore")) > MAX_CSV_BYTES:
        raise ValueError("That file is too large. Export a shorter date range from Hevy.")

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("The file has no header row.")
    fields = {_normalize_header(f): f for f in reader.fieldnames}
    missing = [c for c in ("title", "start_time", "exercise_title") if c not in fields]
    if missing:
        raise ValueError(
            "This doesn't look like a Hevy export (missing column: " + ", ".join(missing) + "). "
            "In Hevy go to Profile → Settings → Export & Import Data → Export workouts."
        )
    weight_kg_col = fields.get("weight_kg")
    weight_lb_col = fields.get("weight_lbs") or fields.get("weight_lb")

    def get(row, key):
        column = fields.get(key)
        return row.get(column) if column else None

    workouts = {}
    for row_number, row in enumerate(reader, start=2):
        title = (get(row, "title") or "Workout").strip() or "Workout"
        start = _parse_time(get(row, "start_time"), row_number, "start_time")
        if start is None:
            continue
        end = _parse_time(get(row, "end_time"), row_number, "end_time")
        key = (title, start)
        workout = workouts.get(key)
        if workout is None:
            digest = hashlib.sha1(f"{title}|{start.isoformat()}".encode()).hexdigest()[:16]
            workout = workouts[key] = {
                "id": CSV_ID_PREFIX + digest,
                "title": title,
                "start_time": start.isoformat(),
                "end_time": end.isoformat() if end else None,
                "description": (get(row, "description") or "").strip() or None,
                "exercises": [],
                "_exercise_index": {},
            }
        exercise_title = (get(row, "exercise_title") or "").strip()
        if not exercise_title:
            continue
        index = workout["_exercise_index"]
        if exercise_title not in index:
            exercise = {"title": exercise_title, "sets": []}
            index[exercise_title] = exercise
            workout["exercises"].append(exercise)

        weight = None
        if weight_kg_col and _number(row.get(weight_kg_col)) is not None:
            weight = _number(row.get(weight_kg_col))
        elif weight_lb_col and _number(row.get(weight_lb_col)) is not None:
            weight = round(_number(row.get(weight_lb_col)) * LB_TO_KG, 4)
        reps = _number(get(row, "reps"))
        set_type = (get(row, "set_type") or "normal").strip().lower() or "normal"
        distance = _number(get(row, "distance_km"))
        if distance is None and _number(get(row, "distance_miles")) is not None:
            distance = round(_number(get(row, "distance_miles")) * MILE_TO_KM, 4)
        index[exercise_title]["sets"].append({
            "type": set_type,
            "weight_kg": weight,
            "reps": int(reps) if reps is not None else None,
            "distance_km": distance,
            "duration_seconds": _number(get(row, "duration_seconds")),
            "rpe": _number(get(row, "rpe")),
        })

    result = []
    for workout in workouts.values():
        workout.pop("_exercise_index", None)
        result.append(workout)
    if not result:
        raise ValueError("No workouts were found in that file.")
    result.sort(key=lambda w: w["start_time"])
    return result

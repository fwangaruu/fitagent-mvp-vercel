"""Builds the payload for the dashboard widgets from stored workouts.

Everything here is computed from recorded data (no AI needed):
calendar days, selected-workout stats, highest-volume exercise, muscle-group split,
workout length vs average, this-week dots, and the recommendation card.
"""
from datetime import date, datetime, timedelta

from app.analytics.muscle_groups import MUSCLE_ORDER, muscle_set_counts
from app.analytics.report_engine import build_post_workout_report
from app.analytics.workout_analyzer import WorkoutAnalyzer

KG_TO_LB = WorkoutAnalyzer.kg_to_lb(1)
_MIN_PLAUSIBLE_MIN = 5
_MAX_PLAUSIBLE_MIN = 300


def _dt(value):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed.replace(tzinfo=None) if parsed.tzinfo is None else parsed


def workout_day(workout):
    return (workout.get("start_time") or "")[:10]


def duration_minutes(workout):
    start, end = _dt(workout.get("start_time")), _dt(workout.get("end_time"))
    if not start or not end:
        return None
    try:
        minutes = (end - start).total_seconds() / 60
    except TypeError:  # mixed naive/aware timestamps
        return None
    if _MIN_PLAUSIBLE_MIN <= minutes <= _MAX_PLAUSIBLE_MIN:
        return round(minutes)
    return None


def _valid_set(s):
    weight, reps = s.get("weight_kg"), s.get("reps")
    return (s.get("type") == "normal"
            and isinstance(weight, (int, float)) and not isinstance(weight, bool)
            and isinstance(reps, (int, float)) and not isinstance(reps, bool)
            and weight > 0 and reps > 0)


def best_exercise_by_volume(workout):
    """Highest-volume exercise of a workout (weight x reps over normal sets)."""
    rows = []
    for exercise in workout.get("exercises", []):
        sets = [s for s in exercise.get("sets", []) if _valid_set(s)]
        if not sets:
            continue
        volume = sum(s["weight_kg"] * s["reps"] for s in sets)
        top = max(sets, key=lambda s: s["weight_kg"] * s["reps"])
        rows.append({
            "title": exercise.get("title") or "Exercise",
            "volume_kg": round(volume, 1),
            "volume_lb": round(volume * KG_TO_LB, 1),
            "sets": len(sets),
            "total_reps": int(sum(s["reps"] for s in sets)),
            "top_set": {"weight_kg": top["weight_kg"], "weight_lb": round(top["weight_kg"] * KG_TO_LB, 1),
                        "reps": int(top["reps"])},
        })
    if not rows:
        return None
    total = sum(r["volume_kg"] for r in rows) or 1
    best = max(rows, key=lambda r: r["volume_kg"])
    best["share_pct"] = round(best["volume_kg"] / total * 100)
    return best


def _workout_stats(workout):
    summary = (WorkoutAnalyzer([workout]).get_workout_summary() or [{}])[0]
    muscles = muscle_set_counts(workout)
    total_sets = sum(muscles.values()) or 1
    muscle_rows = [
        {"name": name, "sets": muscles[name], "share_pct": round(muscles[name] / total_sets * 100)}
        for name in MUSCLE_ORDER + ["Other"] if name in muscles
    ]
    muscle_rows.sort(key=lambda m: -m["sets"])
    return {
        "id": str(workout.get("id")),
        "title": workout.get("title") or "Workout",
        "date": workout_day(workout),
        "start_time": workout.get("start_time"),
        "duration_minutes": duration_minutes(workout),
        "exercise_count": summary.get("exercise_count", 0),
        "working_sets": summary.get("working_sets", 0),
        "volume_kg": summary.get("volume_kg", 0),
        "volume_lb": summary.get("volume_lb", 0),
        "best_exercise": best_exercise_by_volume(workout),
        "muscles": muscle_rows,
        "exercises": [
            {"title": e.get("title"),
             "sets": len([s for s in e.get("sets", []) if s.get("type") != "warmup"]),
             "volume_kg": round(sum(s["weight_kg"] * s["reps"] for s in e.get("sets", []) if _valid_set(s)), 1)}
            for e in workout.get("exercises", [])
        ],
    }


def _week_dots(workouts, today, training_days):
    monday = today - timedelta(days=today.weekday())
    labels = "MTWTFSS"
    days = []
    for i in range(7):
        day = monday + timedelta(days=i)
        iso = day.isoformat()
        sets = sum(
            sum(len([s for s in e.get("sets", []) if s.get("type") != "warmup"])
                for e in w.get("exercises", []))
            for w in workouts if workout_day(w) == iso
        )
        sessions = sum(1 for w in workouts if workout_day(w) == iso)
        days.append({"date": iso, "label": labels[i], "sessions": sessions, "sets": sets,
                     "is_today": day == today})
    return {"days": days, "sessions": sum(d["sessions"] for d in days), "target": int(training_days)}


def _recommendations(workouts, selected, settings):
    """Recommendations for the selected workout, using only data up to that workout."""
    cutoff = selected.get("start_time") or ""
    history = [w for w in workouts if (w.get("start_time") or "") <= cutoff] or [selected]
    try:
        report = build_post_workout_report(history, selected, settings)
    except (ValueError, TypeError):
        return []
    return [
        {"category": r["category"], "title": r["title"],
         "explanation": r["explanation"], "action": r["action"]}
        for r in report.get("recommendations", [])
    ][:6]


def build_dashboard(workouts, settings, selected_id=None, today=None):
    """workouts: list of workout dicts (any order). today: date for 'this week' and the calendar."""
    today = today or date.today()
    settings = settings or {}
    ordered = sorted(workouts, key=lambda w: w.get("start_time") or "")
    payload = {
        "has_data": bool(ordered),
        "workouts_total": len(ordered),
        "today": today.isoformat(),
        "workout_days": {},
        "selected": None,
        "average_duration_minutes": None,
        "week": _week_dots(ordered, today, settings.get("training_days", 3)),
        "recommendations": [],
    }
    if not ordered:
        return payload

    days = {}
    for w in ordered:
        day = workout_day(w)
        if day:
            days.setdefault(day, []).append(str(w.get("id")))
    payload["workout_days"] = days

    durations = [d for d in (duration_minutes(w) for w in ordered[-30:]) if d]
    if durations:
        payload["average_duration_minutes"] = round(sum(durations) / len(durations))

    selected = next((w for w in ordered if str(w.get("id")) == str(selected_id)), None) if selected_id else None
    selected = selected or ordered[-1]
    payload["selected"] = _workout_stats(selected)
    payload["recommendations"] = _recommendations(ordered, selected, settings)
    return payload

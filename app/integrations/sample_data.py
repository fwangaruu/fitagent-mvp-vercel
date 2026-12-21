"""Deterministic sample workouts so a new tester can explore the app before importing real data."""
import random
from datetime import date, datetime, timedelta

SAMPLE_ID_PREFIX = "sample-"

_PLANS = {
    "Push Day": [("Bench Press (Barbell)", 60, 8), ("Incline Dumbbell Press", 24, 10),
                 ("Overhead Press (Dumbbell)", 20, 10), ("Lateral Raise (Dumbbell)", 8, 14),
                 ("Triceps Pushdown (Cable)", 25, 12)],
    "Pull Day": [("Lat Pulldown (Cable)", 50, 10), ("Bent Over Row (Barbell)", 55, 8),
                 ("Seated Row (Cable)", 45, 12), ("Face Pull (Cable)", 20, 15),
                 ("Bicep Curl (Dumbbell)", 12, 12)],
    "Leg Day": [("Squat (Barbell)", 80, 6), ("Romanian Deadlift (Barbell)", 70, 8),
                ("Leg Press (Machine)", 140, 12), ("Seated Leg Curl (Machine)", 40, 12),
                ("Standing Calf Raise (Machine)", 50, 15)],
}


def build_sample_workouts(today=None, weeks=10, seed=7):
    """Return Hevy-shaped workouts for roughly the last `weeks` weeks, ending before `today`."""
    today = today or date.today()
    rng = random.Random(seed)
    cycle = list(_PLANS)
    workouts = []
    start_day = today - timedelta(days=weeks * 7)
    n = 0
    for offset in range(weeks * 7):
        day = start_day + timedelta(days=offset)
        if day >= today or day.weekday() not in (0, 1, 3, 5):
            continue
        if rng.random() < 0.15:  # occasionally skip a day
            continue
        title = cycle[n % len(cycle)]
        progress = 1 + (offset / (weeks * 7)) * 0.12
        hour = rng.choice((7, 12, 17, 18))
        start = datetime(day.year, day.month, day.day, hour, rng.choice((0, 15, 30)))
        duration = rng.randint(42, 78)
        exercises = []
        for name, base_weight, reps in _PLANS[title]:
            weight = round(base_weight * progress / 2.5) * 2.5
            sets = [{"type": "warmup", "weight_kg": round(weight * 0.5 / 2.5) * 2.5, "reps": reps}]
            for _ in range(3):
                sets.append({"type": "normal", "weight_kg": weight,
                             "reps": max(5, reps + rng.choice((-2, -1, 0, 0, 1)))})
            exercises.append({"title": name, "sets": sets})
        workouts.append({
            "id": f"{SAMPLE_ID_PREFIX}{start.strftime('%Y%m%d%H%M')}",
            "title": title,
            "start_time": start.isoformat(),
            "end_time": (start + timedelta(minutes=duration)).isoformat(),
            "exercises": exercises,
        })
        n += 1
    return workouts

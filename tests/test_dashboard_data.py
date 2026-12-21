from datetime import date
from app.analytics.dashboard_data import build_dashboard, best_exercise_by_volume, duration_minutes


def workout(wid, day, minutes=60, bench=(60, 8), curl=(15, 12)):
    return {
        "id": wid, "title": "Push", "start_time": f"{day}T10:00:00", "end_time": None if minutes is None else f"{day}T{10 + minutes // 60:02d}:{minutes % 60:02d}:00",
        "exercises": [
            {"title": "Bench Press (Barbell)", "sets": [{"type": "warmup", "weight_kg": 20, "reps": 10}] + [{"type": "normal", "weight_kg": bench[0], "reps": bench[1]}] * 3},
            {"title": "Bicep Curl (Dumbbell)", "sets": [{"type": "normal", "weight_kg": curl[0], "reps": curl[1]}] * 3},
        ],
    }


def test_best_exercise_is_highest_volume_not_heaviest():
    w = workout("a", "2026-12-18", bench=(60, 8), curl=(15, 12))
    best = best_exercise_by_volume(w)
    assert best["title"] == "Bench Press (Barbell)"
    assert best["volume_kg"] == 60 * 8 * 3
    assert best["top_set"] == {"weight_kg": 60, "weight_lb": 132.3, "reps": 8}
    assert best["share_pct"] == round(1440 / (1440 + 540) * 100)


def test_duration_and_missing_duration():
    assert duration_minutes(workout("a", "2026-12-18", minutes=75)) == 75
    assert duration_minutes(workout("a", "2026-12-18", minutes=None)) is None


def test_dashboard_selects_latest_and_supports_choosing_a_workout():
    ws = [workout("a", "2026-12-10"), workout("b", "2026-12-18", minutes=45)]
    today = date(2026, 12, 20)
    latest = build_dashboard(ws, {"training_days": 3}, today=today)
    assert latest["selected"]["id"] == "b" and latest["selected"]["duration_minutes"] == 45
    assert latest["average_duration_minutes"] == 52 or latest["average_duration_minutes"] == 53
    assert latest["workout_days"] == {"2026-12-10": ["a"], "2026-12-18": ["b"]}
    chosen = build_dashboard(ws, {"training_days": 3}, selected_id="a", today=today)
    assert chosen["selected"]["id"] == "a"
    assert {m["name"] for m in chosen["selected"]["muscles"]} == {"Chest", "Biceps"}


def test_week_counts_sessions_monday_to_sunday():
    ws = [workout("a", "2026-12-14"), workout("b", "2026-12-18"), workout("c", "2026-12-07")]
    dash = build_dashboard(ws, {"training_days": 4}, today=date(2026, 12, 20))
    assert dash["week"]["sessions"] == 2 and dash["week"]["target"] == 4
    assert [d["label"] for d in dash["week"]["days"]] == list("MTWTFSS")


def test_empty_dashboard_is_safe():
    dash = build_dashboard([], {}, today=date(2026, 12, 20))
    assert dash["has_data"] is False and dash["selected"] is None


def test_recommendation_ignores_workouts_after_the_selected_one():
    older = workout("a", "2026-12-01", bench=(60, 12))   # hit the 12-rep target -> increase
    newer = workout("b", "2026-12-15", bench=(70, 6))
    dash = build_dashboard([older, newer], {"target_reps": 12, "increment_lb": 5}, selected_id="a", today=date(2026, 12, 20))
    assert any(r["title"].startswith("Consider increasing Bench") for r in dash["recommendations"])

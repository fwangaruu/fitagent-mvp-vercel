from app.analytics.report_engine import build_post_workout_report, build_weekly_report


def make_workout(workout_id="w1", date="2026-12-19T10:00:00Z", reps=(12, 12, 12)):
    return {
        "id": workout_id,
        "title": "Push",
        "start_time": date,
        "exercises": [{
            "title": "Bench Press",
            "sets": [{"type": "normal", "weight_kg": 50, "reps": r} for r in reps]
        }]
    }


def test_post_workout_report_uses_progression_tracker():
    workout = make_workout()
    report = build_post_workout_report([workout], workout, {"target_reps": 12, "increment_lb": 5})
    assert report["report_type"] == "post_workout"
    assert report["metrics"]["working_sets"] == 3
    assert report["progression"][0]["status"] == "increase_weight"


def test_weekly_report_returns_structured_metrics():
    report = build_weekly_report([make_workout()], now=None)
    assert report["report_type"] == "weekly"
    assert report["metrics"]["workouts"] in (0, 1)
    assert "limitations" in report

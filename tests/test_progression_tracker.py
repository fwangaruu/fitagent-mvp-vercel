
import pytest

from app.analytics.progression_tracker import ProgressionTracker


KG_PER_LB = 1 / 2.2046226218


def make_workout(date, reps, weight_lb=135):
    return {
        "title": "Push Day",
        "start_time": date,
        "exercises": [
            {
                "title": "Bench Press",
                "sets": [
                    {
                        "type": "normal",
                        "weight_kg": weight_lb * KG_PER_LB,
                        "reps": rep
                    }
                    for rep in reps
                ]
            }
        ]
    }


def test_recommend_weight_increase():
    workouts = [
        make_workout(
            "2026-12-15T10:00:00Z",
            [12, 12, 12]
        )
    ]

    tracker = ProgressionTracker(workouts)

    result = tracker.get_recommendation("Bench Press")

    assert result["status"] == "increase_weight"
    assert result["recommended_weight_lb"] == 140


def test_maintain_current_weight():
    workouts = [
        make_workout(
            "2026-12-15T10:00:00Z",
            [12, 10, 9]
        )
    ]

    tracker = ProgressionTracker(workouts)

    result = tracker.get_recommendation("Bench Press")

    assert result["status"] == "maintain_weight"
    assert result["recommended_weight_lb"] == 135


def test_custom_exercise_settings():
    workouts = [
        make_workout(
            "2026-12-15T10:00:00Z",
            [15, 15, 15]
        )
    ]

    # Change the exercise name in the sample data.
    workouts[0]["exercises"][0]["title"] = "Chest Fly"

    settings = {
        "Chest Fly": {
            "target_reps": 15,
            "increment_lb": 2.5
        }
    }

    tracker = ProgressionTracker(
        workouts,
        exercise_settings=settings
    )

    result = tracker.get_recommendation("Chest Fly")

    assert result["status"] == "increase_weight"
    assert result["recommended_weight_lb"] == 137.5


def test_exercise_without_history():
    tracker = ProgressionTracker([])

    result = tracker.get_recommendation("Bench Press")

    assert result["status"] == "no_data"


def test_mixed_weights_require_manual_review():
    workout = make_workout(
        "2026-12-15T10:00:00Z",
        [12, 12, 12]
    )

    workout["exercises"][0]["sets"][1]["weight_kg"] *= 1.1

    tracker = ProgressionTracker([workout])

    result = tracker.get_recommendation("Bench Press")

    assert result["status"] == "manual_review"


def test_invalid_settings():
    tracker = ProgressionTracker(
        [],
        exercise_settings={
            "Bench Press": {
                "target_reps": 0
            }
        }
    )

    with pytest.raises(ValueError):
        tracker.get_recommendation("Bench Press")

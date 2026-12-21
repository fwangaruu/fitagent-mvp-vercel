
from app.analytics.workout_analyzer import WorkoutAnalyzer


sample_workouts = [
    {
        "title": "Day 1",
        "start_time": "2026-12-15T10:00:00Z",
        "exercises": [
            {
                "title": "Bench Press",
                "sets": [
                    {
                        "type": "normal",
                        "weight_kg": 60,
                        "reps": 10
                    },
                    {
                        "type": "normal",
                        "weight_kg": 60,
                        "reps": 8
                    }
                ]
            }
        ]
    },
    {
        "title": "Day 2",
        "start_time": "2026-12-17T10:00:00Z",
        "exercises": [
            {
                "title": "Bench Press",
                "sets": [
                    {
                        "type": "normal",
                        "weight_kg": 65,
                        "reps": 8
                    }
                ]
            }
        ]
    }
]


def test_total_volume():
    analyzer = WorkoutAnalyzer(sample_workouts)

    result = analyzer.get_total_volume()

    assert result["total_sets"] == 3
    assert result["total_volume_kg"] == 1600


def test_exercise_history():
    analyzer = WorkoutAnalyzer(sample_workouts)

    history = analyzer.get_exercise_history("Bench Press")

    assert len(history) == 2
    assert history[0]["max_weight_kg"] == 60
    assert history[1]["max_weight_kg"] == 65


def test_workout_summary():
    analyzer = WorkoutAnalyzer(sample_workouts)

    summary = analyzer.get_workout_summary()

    assert len(summary) == 2
    assert summary[0]["working_sets"] == 2

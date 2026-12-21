import pytest
from app.analytics.muscle_groups import muscle_for_exercise, muscle_set_counts


@pytest.mark.parametrize("name,muscle", [
    ("Bench Press (Barbell)", "Chest"), ("Incline Dumbbell Press", "Chest"), ("Chest Fly (Machine)", "Chest"),
    ("Lat Pulldown (Cable)", "Back"), ("Bent Over Row (Barbell)", "Back"), ("Chest Supported Row", "Back"),
    ("Deadlift (Barbell)", "Back"), ("Pull Up", "Back"),
    ("Overhead Press (Barbell)", "Shoulders"), ("Lateral Raise (Dumbbell)", "Shoulders"),
    ("Upright Row (Barbell)", "Shoulders"), ("Face Pull (Cable)", "Shoulders"),
    ("Bicep Curl (Dumbbell)", "Biceps"), ("Hammer Curl", "Biceps"),
    ("Triceps Pushdown (Cable)", "Triceps"), ("Skullcrusher (Barbell)", "Triceps"), ("Triceps Dip", "Triceps"),
    ("Squat (Barbell)", "Quads"), ("Leg Press (Machine)", "Quads"), ("Bulgarian Split Squat", "Quads"),
    ("Romanian Deadlift (Barbell)", "Hamstrings"), ("Seated Leg Curl (Machine)", "Hamstrings"),
    ("Hip Thrust (Barbell)", "Glutes"), ("Standing Calf Raise (Machine)", "Calves"),
    ("Crunch", "Core"), ("Hanging Leg Raise", "Core"), ("Plank", "Core"),
    ("Underwater Basket Weaving", "Other"), ("", "Other"),
])
def test_muscle_mapping(name, muscle):
    assert muscle_for_exercise(name) == muscle


def test_warmup_sets_are_not_counted():
    workout = {"exercises": [{"title": "Squat", "sets": [{"type": "warmup"}, {"type": "normal"}, {"type": "normal"}]}]}
    assert muscle_set_counts(workout) == {"Quads": 2}

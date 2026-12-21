from app.storage.database import WorkoutDatabase
from app.analytics.workout_analyzer import WorkoutAnalyzer
from app.analytics.progression_tracker import ProgressionTracker


def main():

    # Retrieve locally stored workout history
    database = WorkoutDatabase()

    workouts = database.get_all_workouts()

    print(f"\nLoaded {len(workouts)} workouts.")

    # Initialize analytics
    analyzer = WorkoutAnalyzer(workouts)
    tracker = ProgressionTracker(workouts)

    # Overall training volume
    print("\n========== TRAINING VOLUME ==========")

    print(analyzer.get_total_volume())

    # Workout summaries
    print("\n========== WORKOUT HISTORY ==========")

    for workout in analyzer.get_workout_summary():
        print(workout)

    # Progressive overload recommendations
    print("\n========== PROGRESSION ==========")

    exercises = set()

    for workout in workouts:
        for exercise in workout.get("exercises", []):
            if exercise.get("title"):
                exercises.add(exercise["title"])

    for exercise_name in sorted(exercises):

        result = tracker.get_recommendation(exercise_name)

        print(f"\n{exercise_name}")
        print("Status:", result["status"])
        print("Recommendation:", result["message"])


if __name__ == "__main__":
    main()
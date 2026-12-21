
import json

from app.integrations.hevy_client import HevyClient
from app.analytics.workout_analyzer import WorkoutAnalyzer
from app.analytics.progression_tracker import ProgressionTracker


def main():

    hevy = HevyClient()

    try:
        # 1. Retrieve workouts from Hevy
        result = hevy.get_workouts(
            page=1,
            page_size=5
        )

        workouts = result.get("workouts", [])

        print("\nSuccessfully connected to Hevy!")
        print(f"Workouts retrieved: {len(workouts)}")

        # 2. Initialize analytics
        analyzer = WorkoutAnalyzer(workouts)

        tracker = ProgressionTracker(
            workouts,
            exercise_settings={
                "Bench Press": {
                    "target_reps": 12,
                    "increment_lb": 5
                },
                "Chest Fly": {
                    "target_reps": 12,
                    "increment_lb": 2.5
                },
                "Rear Delt Fly": {
                    "target_reps": 15,
                    "increment_lb": 2.5
                }
            }
        )

        # 3. General workout analytics
        print("\n========== WORKOUT ANALYTICS ==========")

        print("\nTotal Training Volume:")
        print(analyzer.get_total_volume())

        print("\nWorkout Summaries:")

        for summary in analyzer.get_workout_summary():
            print(summary)

        # 4. Progressive overload analysis
        print("\n========== PROGRESSION ANALYSIS ==========")

        exercises = set()

        for workout in workouts:
            for exercise in workout.get("exercises", []):
                if exercise.get("title"):
                    exercises.add(exercise["title"])

        for exercise_name in sorted(exercises):

            recommendation = tracker.get_recommendation(
                exercise_name
            )

            print(f"\nExercise: {exercise_name}")
            print(f"Status: {recommendation['status']}")
            print(f"Recommendation: {recommendation['message']}")

            if recommendation["status"] in (
                "increase_weight",
                "maintain_weight"
            ):
                print(
                    "Current weight:",
                    recommendation["current_weight_lb"],
                    "lb"
                )

                print(
                    "Recommended weight:",
                    recommendation["recommended_weight_lb"],
                    "lb"
                )

                print(
                    "Latest reps:",
                    recommendation["set_reps"]
                )

        # 5. Display raw data if needed
        # Uncomment this when debugging:
        #
        # print(json.dumps(workouts, indent=2))

    finally:
        hevy.close()


if __name__ == "__main__":
    main()

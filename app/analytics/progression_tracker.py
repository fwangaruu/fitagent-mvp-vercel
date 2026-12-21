
class ProgressionTracker:
    """
    Evaluates exercise performance and recommends progressive overload.

    Default progression:
    - Target: 12 reps per set
    - Increase: 5 lb
    - New weight target: 6-8 reps

    Individual exercise settings can override these defaults.
    """

    KG_TO_LB = 2.2046226218
    DEFAULT_TARGET_REPS = 12
    DEFAULT_INCREMENT_LB = 5
    MIN_REPS_AFTER_INCREASE = 6
    MAX_REPS_AFTER_INCREASE = 8

    def __init__(self, workouts, exercise_settings=None):
        if not isinstance(workouts, list):
            raise TypeError("Workouts must be provided as a list.")

        self.workouts = workouts
        self.exercise_settings = {
            name.casefold(): settings
            for name, settings in (exercise_settings or {}).items()
        }

    @staticmethod
    def _valid_number(value):
        return (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
        )

    def _get_settings(self, exercise_name):
        settings = self.exercise_settings.get(
            exercise_name.casefold(), {}
        )

        target_reps = settings.get(
            "target_reps", self.DEFAULT_TARGET_REPS
        )
        increment_lb = settings.get(
            "increment_lb", self.DEFAULT_INCREMENT_LB
        )

        if (
            not isinstance(target_reps, int)
            or isinstance(target_reps, bool)
            or target_reps <= 0
        ):
            raise ValueError("target_reps must be a positive integer.")

        if (
            not self._valid_number(increment_lb)
            or increment_lb <= 0
        ):
            raise ValueError("increment_lb must be positive.")

        return {
            "target_reps": target_reps,
            "increment_lb": increment_lb
        }

    def get_recommendation(self, exercise_name):
        """
        Analyze the latest recorded workout for an exercise
        and recommend whether to maintain or increase weight.
        """

        settings = self._get_settings(exercise_name)
        target_reps = settings["target_reps"]
        increment_lb = settings["increment_lb"]

        # Find all matching exercise sessions.
        sessions = []

        for workout in self.workouts:
            for exercise in workout.get("exercises", []):

                title = exercise.get("title", "")

                if title.casefold() != exercise_name.casefold():
                    continue

                valid_sets = [
                    workout_set
                    for workout_set in exercise.get("sets", [])
                    if workout_set.get("type") == "normal"
                    and self._valid_number(
                        workout_set.get("weight_kg")
                    )
                    and self._valid_number(
                        workout_set.get("reps")
                    )
                    and workout_set["weight_kg"] > 0
                    and workout_set["reps"] > 0
                ]

                if valid_sets:
                    sessions.append({
                        "date": workout.get("start_time"),
                        "workout": workout.get("title"),
                        "sets": valid_sets
                    })

        if not sessions:
            return {
                "exercise": exercise_name,
                "status": "no_data",
                "message": "No valid working sets found for this exercise."
            }

        # ISO timestamps sort chronologically.
        latest_session = max(
            sessions,
            key=lambda session: session["date"] or ""
        )

        latest_sets = latest_session["sets"]

        weights = [
            workout_set["weight_kg"]
            for workout_set in latest_sets
        ]

        reps = [
            workout_set["reps"]
            for workout_set in latest_sets
        ]

        # Our current progression rule assumes consistent
        # working weights across sets.
        if max(weights) - min(weights) > 0.01:
            return {
                "exercise": exercise_name,
                "status": "manual_review",
                "message": (
                    "Your latest working sets use different weights. "
                    "Review the exercise before applying an automatic "
                    "weight recommendation."
                ),
                "date": latest_session["date"],
                "set_weights_kg": weights,
                "set_reps": reps
            }

        current_weight_kg = weights[0]
        current_weight_lb = current_weight_kg * self.KG_TO_LB

        all_sets_completed = all(
            rep >= target_reps for rep in reps
        )

        if all_sets_completed:
            recommended_weight_lb = (
                current_weight_lb + increment_lb
            )

            recommended_weight_kg = (
                recommended_weight_lb / self.KG_TO_LB
            )

            status = "increase_weight"

            message = (
                f"You reached {target_reps} reps on every set. "
                f"Increase your weight by {increment_lb} lb next session."
            )

        else:
            recommended_weight_lb = current_weight_lb
            recommended_weight_kg = current_weight_kg

            status = "maintain_weight"

            message = (
                f"Continue with your current weight. "
                f"Your target is {target_reps} reps on every set."
            )

        return {
            "exercise": exercise_name,
            "status": status,
            "message": message,
            "date": latest_session["date"],
            "workout": latest_session["workout"],
            "target_reps": target_reps,
            "increment_lb": increment_lb,
            "current_weight_lb": round(current_weight_lb, 2),
            "recommended_weight_lb": round(
                recommended_weight_lb, 2
            ),
            "recommended_weight_kg": round(
                recommended_weight_kg, 4
            ),
            "set_reps": reps,
            "sets_completed": len(reps),
            "all_sets_completed": all_sets_completed,
            "minimum_reps_after_increase": (
                self.MIN_REPS_AFTER_INCREASE
                if all_sets_completed else None
            ),
            "maximum_reps_after_increase": (
                self.MAX_REPS_AFTER_INCREASE
                if all_sets_completed else None
            )
        }

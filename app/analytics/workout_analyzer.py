
from collections import defaultdict


class WorkoutAnalyzer:
    """
    Analyzes workout data retrieved from the Hevy API.

    All original weights are stored and calculated in kilograms.
    """

    def __init__(self, workouts):
        if not isinstance(workouts, list):
            raise TypeError("Workouts must be provided as a list.")

        self.workouts = workouts

    @staticmethod
    def kg_to_lb(weight_kg):
        """Convert kilograms to pounds."""
        return weight_kg * 2.2046226218

    @staticmethod
    def _valid_number(value):
        return (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
        )

    def get_total_volume(self, set_types=("normal",)):
        """
        Calculate total training volume.

        Volume = weight x repetitions.

        By default, only normal working sets are included.
        """
        total_volume = 0.0
        total_sets = 0

        for workout in self.workouts:
            for exercise in workout.get("exercises", []):
                for workout_set in exercise.get("sets", []):

                    if workout_set.get("type") not in set_types:
                        continue

                    weight = workout_set.get("weight_kg")
                    reps = workout_set.get("reps")

                    if not self._valid_number(weight):
                        continue

                    if not self._valid_number(reps):
                        continue

                    if weight <= 0 or reps <= 0:
                        continue

                    total_volume += weight * reps
                    total_sets += 1

        return {
            "total_volume_kg": round(total_volume, 2),
            "total_volume_lb": round(
                self.kg_to_lb(total_volume), 2
            ),
            "total_sets": total_sets
        }

    def get_exercise_history(self, exercise_name):
        """
        Retrieve historical performance for an exercise.
        """
        history = []

        for workout in self.workouts:

            for exercise in workout.get("exercises", []):

                title = exercise.get("title", "")

                if title.casefold() != exercise_name.casefold():
                    continue

                sets = exercise.get("sets", [])

                valid_sets = [
                    s for s in sets
                    if self._valid_number(s.get("weight_kg"))
                    and self._valid_number(s.get("reps"))
                    and s.get("weight_kg") > 0
                    and s.get("reps") > 0
                    and s.get("type") == "normal"
                ]

                if not valid_sets:
                    continue

                volume = sum(
                    s["weight_kg"] * s["reps"]
                    for s in valid_sets
                )

                history.append({
                    "workout": workout.get("title"),
                    "date": workout.get("start_time"),
                    "exercise": title,
                    "sets": len(valid_sets),
                    "total_reps": sum(
                        s["reps"] for s in valid_sets
                    ),
                    "max_weight_kg": max(
                        s["weight_kg"] for s in valid_sets
                    ),
                    "max_weight_lb": round(
                        self.kg_to_lb(
                            max(s["weight_kg"] for s in valid_sets)
                        ), 2
                    ),
                    "volume_kg": round(volume, 2),
                    "volume_lb": round(
                        self.kg_to_lb(volume), 2
                    )
                })

        return sorted(
            history,
            key=lambda item: item["date"] or ""
        )

    def get_workout_summary(self):
        """
        Return basic statistics for each workout.
        """
        summaries = []

        for workout in self.workouts:

            exercise_count = len(
                workout.get("exercises", [])
            )

            set_count = 0
            total_volume = 0.0

            for exercise in workout.get("exercises", []):
                for workout_set in exercise.get("sets", []):

                    if workout_set.get("type") != "normal":
                        continue

                    weight = workout_set.get("weight_kg")
                    reps = workout_set.get("reps")

                    if (
                        self._valid_number(weight)
                        and self._valid_number(reps)
                        and weight > 0
                        and reps > 0
                    ):
                        set_count += 1
                        total_volume += weight * reps

            summaries.append({
                "workout": workout.get("title"),
                "date": workout.get("start_time"),
                "exercise_count": exercise_count,
                "working_sets": set_count,
                "volume_kg": round(total_volume, 2),
                "volume_lb": round(
                    self.kg_to_lb(total_volume), 2
                )
            })

        return summaries

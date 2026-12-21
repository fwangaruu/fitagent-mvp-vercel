
from app.integrations.hevy_client import HevyClient
from app.storage.database import (
    initialize_database,
    save_workouts,
    get_workout_count,
)


def main():
    hevy = HevyClient()

    try:
        print("\nStarting Hevy workout synchronization...")

        # 1. Check the number of workouts in Hevy before syncing.
        count_before = hevy.get_workout_count()

        print(f"Workouts in Hevy: {count_before}")

        # 2. Download the complete workout history.
        print("\nDownloading workout history...")

        workouts = hevy.get_all_workouts(page_size=10)

        print(f"Workouts downloaded: {len(workouts)}")

        # 3. Check the Hevy count again to detect changes during syncing.
        count_after = hevy.get_workout_count()

        if count_before != count_after:
            raise RuntimeError(
                "Your Hevy workout count changed during synchronization. "
                "Please run the sync again."
            )

        # 4. Verify that all workouts were downloaded.
        if len(workouts) != count_after:
            raise RuntimeError(
                f"Workout count mismatch. "
                f"Hevy reports {count_after}, "
                f"but we downloaded {len(workouts)}."
            )

        # 5. Initialize the local database.
        initialize_database()

        # 6. Save workouts to SQLite.
        # Existing workout IDs are updated rather than duplicated.
        print("\nSaving workouts to local database...")

        save_workouts(workouts)

        # 7. Verify the local database count.
        database_count = get_workout_count()

        print("\n------------------------------")
        print("Synchronization complete!")
        print("------------------------------")

        print(f"Hevy workout count: {count_after}")
        print(f"Workouts downloaded: {len(workouts)}")
        print(f"Workouts in database: {database_count}")

        if database_count < count_after:
            raise RuntimeError(
                "The database contains fewer workouts than Hevy."
            )

        print("\nYour workout history is saved locally.")

    finally:
        hevy.close()


if __name__ == "__main__":
    main()

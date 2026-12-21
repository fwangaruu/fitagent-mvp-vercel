import os
import requests
from dotenv import load_dotenv

load_dotenv()


class HevyClient:
    """Small Hevy API client. Accepts a per-user key or legacy .env key."""

    BASE_URL = "https://api.hevyapp.com/v1"

    def __init__(self, api_key=None, session=None):
        self.api_key = api_key or os.getenv("HEVY_API_KEY")
        if not self.api_key:
            raise ValueError("A Hevy API key is required.")
        self.session = session or requests.Session()
        self.session.headers.update({
            "api-key": self.api_key,
            "Accept": "application/json"
        })

    def _get(self, endpoint, params=None):
        try:
            response = self.session.get(
                f"{self.BASE_URL}{endpoint}", params=params, timeout=20
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as error:
            status = getattr(getattr(error, "response", None), "status_code", "unknown")
            raise RuntimeError(f"Hevy API returned HTTP {status}. Check the API key and permissions.") from error
        except requests.exceptions.RequestException as error:
            raise RuntimeError("Unable to communicate with Hevy.") from error
        except ValueError as error:
            raise RuntimeError("Hevy returned invalid JSON.") from error

    def get_workouts(self, page=1, page_size=10):
        if page < 1:
            raise ValueError("Page must be at least 1.")
        if not 1 <= page_size <= 10:
            raise ValueError("Page size must be between 1 and 10.")
        result = self._get("/workouts", {"page": page, "pageSize": page_size})
        if not isinstance(result, dict) or not isinstance(result.get("workouts"), list):
            raise RuntimeError("Hevy returned an unexpected workouts response.")
        return result

    def get_all_workouts(self, page_size=10):
        if not 1 <= page_size <= 10:
            raise ValueError("Page size must be between 1 and 10.")
        first = self.get_workouts(page=1, page_size=page_size)
        page_count = first.get("page_count")
        if not isinstance(page_count, int) or isinstance(page_count, bool) or page_count < 1:
            raise RuntimeError("Hevy returned an invalid page_count.")
        workouts = list(first["workouts"])
        for page in range(2, page_count + 1):
            result = self.get_workouts(page=page, page_size=page_size)
            workouts.extend(result["workouts"])
        unique = {}
        for workout in workouts:
            workout_id = workout.get("id")
            if not workout_id:
                raise RuntimeError("A workout is missing its ID.")
            unique[str(workout_id)] = workout
        return list(unique.values())

    def get_workout_count(self):
        result = self._get("/workouts/count")
        count = result.get("workout_count") if isinstance(result, dict) else None
        if not isinstance(count, int) or isinstance(count, bool):
            raise RuntimeError("Hevy returned an invalid workout count.")
        return count

    def close(self):
        self.session.close()

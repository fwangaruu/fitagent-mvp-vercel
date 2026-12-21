import json
import pytest
from app.storage import database as db


@pytest.fixture
def isolated_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DATABASE_PATH", tmp_path / "test.db")
    db.initialize_database()
    return db


def workout(workout_id, title):
    return {
        "id": workout_id, "title": title, "start_time": "2026-12-19T10:00:00Z",
        "updated_at": None, "exercises": []
    }


def test_same_hevy_workout_id_can_exist_for_two_users(isolated_db):
    isolated_db.save_workouts([workout("same-id", "User A session")], user_id="user-a")
    isolated_db.save_workouts([workout("same-id", "User B session")], user_id="user-b")
    assert isolated_db.get_workout_count("user-a") == 1
    assert isolated_db.get_workout_count("user-b") == 1
    assert isolated_db.get_all_workouts("user-a")[0]["title"] == "User A session"
    assert isolated_db.get_all_workouts("user-b")[0]["title"] == "User B session"


def test_report_reads_are_user_scoped(isolated_db):
    isolated_db.create_user("a@example.com", "A", "hash")
    user = isolated_db.get_user_by_email("a@example.com")
    report_id = isolated_db.save_report(user["id"], "weekly", "Report", "Summary", {"metrics": {}})
    assert len(isolated_db.get_reports(user["id"])) == 1
    assert isolated_db.get_reports("another-user") == []

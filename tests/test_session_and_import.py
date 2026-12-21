import pytest
from app import services
from app.integrations.hevy_csv import parse_hevy_csv
from app.integrations.sample_data import build_sample_workouts
from app.storage import database as db
from app.web import session
from datetime import date


@pytest.fixture(autouse=True)
def secret(monkeypatch):
    monkeypatch.setenv("FITAGENT_SESSION_SECRET", "test-secret")


def test_session_token_roundtrip_and_tamper_and_expiry():
    token = session.create_token("user-1", now=1_000)
    assert session.read_token(token, now=1_500) == "user-1"
    assert session.read_token(token[:-2] + "xx", now=1_500) is None
    assert session.read_token("user-2." + token.split(".", 1)[1], now=1_500) is None
    assert session.read_token(token, now=1_000 + session.MAX_AGE_SECONDS + 1) is None
    assert session.read_token("garbage") is None


@pytest.fixture
def user(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DATABASE_PATH", tmp_path / "t.db")
    db.initialize_database()
    db.create_user("a@example.com", "A", "hash")
    return db.get_user_by_email("a@example.com")["id"]


CSV = ("title,start_time,end_time,exercise_title,set_type,weight_kg,reps\n"
       '"Push","2026-12-19 10:00","2026-12-19 11:00","Bench Press","normal",60,8\n')


def test_real_import_replaces_sample_data_and_is_idempotent(user):
    services.import_workouts(user, build_sample_workouts(date(2026, 12, 20)), "sample")
    assert db.get_workout_count(user) > 10
    first = services.import_workouts(user, parse_hevy_csv(CSV), "csv")
    assert first["new"] == 1 and first["total"] == 1
    again = services.import_workouts(user, parse_hevy_csv(CSV), "csv")
    assert again["new"] == 0 and again["total"] == 1
    assert len(db.get_reports(user)) == 1  # post-workout report only for the newest new workout


def test_csv_and_api_copy_of_same_workout_is_kept_once(user):
    api_workout = {"id": "hevy-uuid", "title": "Push", "start_time": "2026-12-19T10:00:00+00:00",
                   "exercises": [{"title": "Bench Press", "sets": [{"type": "normal", "weight_kg": 60, "reps": 8}]}]}
    services.import_workouts(user, parse_hevy_csv(CSV), "csv")
    services.import_workouts(user, [api_workout], "api")
    assert [w["id"] for w in db.get_all_workouts(user)] == ["hevy-uuid"]
    skipped = services.import_workouts(user, parse_hevy_csv(CSV), "csv")
    assert skipped["skipped_duplicates"] == 1 and db.get_workout_count(user) == 1

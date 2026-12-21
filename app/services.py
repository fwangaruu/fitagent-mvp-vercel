"""Shared workout-import logic used by CSV upload, the optional Hevy API sync and sample data."""
from app.analytics.report_engine import build_post_workout_report
from app.integrations.hevy_csv import CSV_ID_PREFIX
from app.integrations.sample_data import SAMPLE_ID_PREFIX
from app.storage import database as db


def _key(workout):
    return (str(workout.get("title") or "").strip().lower(), (workout.get("start_time") or "")[:10])


def import_workouts(user_id, workouts, source):
    """Store workouts and write a post-workout report for the newest new one.

    source: "csv", "api" or "sample". Real data replaces sample data, and a workout that
    arrives from both CSV and the Hevy API (same title + date) is only kept once.
    """
    existing = db.get_all_workouts(user_id)
    before = {str(w.get("id")) for w in existing}
    incoming = list(workouts)
    skipped = 0

    if source != "sample":
        db.delete_workouts_by_prefix(user_id, SAMPLE_ID_PREFIX)
        existing = [w for w in existing if not str(w.get("id")).startswith(SAMPLE_ID_PREFIX)]

    if source == "csv":
        api_keys = {_key(w) for w in existing if not str(w.get("id")).startswith(CSV_ID_PREFIX)}
        kept = [w for w in incoming if _key(w) not in api_keys]
        skipped = len(incoming) - len(kept)
        incoming = kept
    elif source == "api":
        api_keys = {_key(w) for w in incoming}
        stale = [w["id"] for w in existing
                 if str(w.get("id")).startswith(CSV_ID_PREFIX) and _key(w) in api_keys]
        db.delete_workouts(user_id, stale)

    if incoming:
        db.save_workouts(incoming, user_id=user_id)
    new_workouts = [w for w in incoming if str(w.get("id")) not in before]

    if new_workouts and source != "sample":
        latest = max(new_workouts, key=lambda w: w.get("start_time") or "")
        history = db.get_all_workouts(user_id)
        settings = db.get_user_settings(user_id)
        report = build_post_workout_report(history, latest, settings)
        report_id = db.save_report(user_id, "post_workout", report["title"], report["summary"],
                                   report, source_workout_id=latest.get("id"))
        if report["recommendations"]:
            db.save_recommendations(user_id, report_id, report["recommendations"])

    return {"received": len(workouts), "new": len(new_workouts), "skipped_duplicates": skipped,
            "total": db.get_workout_count(user_id)}

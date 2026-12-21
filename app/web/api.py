"""Fitagent JSON API (FastAPI). Replaces the Streamlit presentation layer; reuses all existing
storage, analytics, security, Hevy and AI modules."""
import os
from datetime import date
from pathlib import Path
from typing import Literal, Optional

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app import services
from app.agent.fitness_agent import answer_question
from app.analytics.dashboard_data import build_dashboard, duration_minutes
from app.analytics.report_engine import build_weekly_report
from app.analytics.workout_analyzer import WorkoutAnalyzer
from app.integrations.hevy_client import HevyClient
from app.integrations.hevy_csv import parse_hevy_csv
from app.integrations.sample_data import build_sample_workouts
from app.security import decrypt_secret, encrypt_secret, hash_password, verify_password
from app.storage import database as db
from app.web import session

app = FastAPI(title="Fitagent", docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def no_store(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


def _fail(status, message):
    raise HTTPException(status_code=status, detail=message)


@app.exception_handler(HTTPException)
async def http_error(_request, exc):
    return JSONResponse({"error": exc.detail}, status_code=exc.status_code)


@app.exception_handler(Exception)
async def unexpected_error(_request, exc):
    # Never leak internals to the browser; the host's logs still get the traceback.
    import logging
    logging.getLogger("fitagent").exception("Unhandled error", exc_info=exc)
    return JSONResponse({"error": "Something went wrong on our side. Please try again."}, status_code=500)


@app.exception_handler(RequestValidationError)
async def validation_error(_request, exc):
    return JSONResponse({"error": "Please check the information you entered and try again."}, status_code=422)


def current_user(request: Request):
    db.initialize_database()
    user_id = session.read_token(request.cookies.get(session.COOKIE_NAME, ""))
    user = db.get_user_by_id(user_id) if user_id else None
    if not user:
        _fail(401, "Please log in.")
    return user


def _set_cookie(request: Request, response: Response, user_id):
    secure = request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"
    response.set_cookie(session.COOKIE_NAME, session.create_token(user_id), max_age=session.MAX_AGE_SECONDS,
                        httponly=True, samesite="lax", secure=secure, path="/")


def _user_payload(user):
    return {"id": user["id"], "name": user["display_name"], "email": user["email"]}


def _parse_today(value):
    try:
        return date.fromisoformat(value) if value else date.today()
    except ValueError:
        return date.today()


def _coach_enabled():
    return bool(os.getenv("OPENAI_API_KEY"))


# ---------- auth ----------
class SignupBody(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: str = Field(min_length=3, max_length=200)
    password: str = Field(min_length=1, max_length=200)


class LoginBody(BaseModel):
    email: str = Field(max_length=200)
    password: str = Field(max_length=200)


@app.post("/api/auth/signup")
def signup(body: SignupBody, request: Request, response: Response):
    db.initialize_database()
    email = body.email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        _fail(400, "Enter a valid email address.")
    try:
        user_id = db.create_user(email, body.name, hash_password(body.password))
    except ValueError as exc:  # weak password or email already registered
        _fail(400, str(exc))
    _set_cookie(request, response, user_id)
    return {"user": _user_payload(db.get_user_by_id(user_id))}


@app.post("/api/auth/login")
def login(body: LoginBody, request: Request, response: Response):
    db.initialize_database()
    user = db.get_user_by_email(body.email)
    if not user or not verify_password(body.password, user["password_hash"]):
        _fail(401, "Email or password is incorrect.")
    _set_cookie(request, response, user["id"])
    return {"user": _user_payload(user)}


@app.post("/api/auth/logout")
def logout(response: Response):
    response.delete_cookie(session.COOKIE_NAME, path="/")
    return {"ok": True}


@app.get("/api/me")
def me(user=Depends(current_user)):
    return {"user": _user_payload(user), "features": {"coach": _coach_enabled()}}


# ---------- dashboard ----------
@app.get("/api/dashboard")
def dashboard(workout_id: Optional[str] = None, today: Optional[str] = None, user=Depends(current_user)):
    workouts = db.get_all_workouts(user["id"])
    settings = db.get_user_settings(user["id"])
    data = build_dashboard(workouts, settings, selected_id=workout_id, today=_parse_today(today))
    data["settings"] = {"preferred_units": settings["preferred_units"], "training_days": settings["training_days"]}
    data["is_sample"] = any(str(w.get("id")).startswith("sample-") for w in workouts)
    return data


# ---------- importing data ----------
class CsvBody(BaseModel):
    csv: str = Field(max_length=5_000_000)


@app.post("/api/import/csv")
def import_csv(body: CsvBody, user=Depends(current_user)):
    try:
        workouts = parse_hevy_csv(body.csv)
    except ValueError as exc:
        _fail(400, str(exc))
    return services.import_workouts(user["id"], workouts, "csv")


@app.post("/api/import/sample")
def import_sample(today: Optional[str] = None, user=Depends(current_user)):
    if db.get_workout_count(user["id"]) > 0:
        _fail(400, "You already have workouts. Clear your data first to load the sample set.")
    return services.import_workouts(user["id"], build_sample_workouts(_parse_today(today)), "sample")


@app.delete("/api/data")
def clear_data(user=Depends(current_user)):
    db.delete_all_user_data(user["id"])
    return {"ok": True}


# ---------- settings ----------
class SettingsBody(BaseModel):
    fitness_goal: Literal["muscle_building", "fat_loss", "body_recomposition", "strength", "general_fitness"]
    experience_level: Literal["beginner", "intermediate", "advanced"]
    preferred_units: Literal["lb", "kg"]
    training_days: int = Field(ge=1, le=7)
    target_reps: int = Field(ge=1, le=30)
    increment_lb: float = Field(ge=0.5, le=50)


def _settings_payload(user_id):
    connection = db.get_hevy_connection(user_id)
    return {
        "settings": db.get_user_settings(user_id),
        "hevy": {"connected": bool(connection), "last_synced_at": connection["last_synced_at"] if connection else None},
        "workouts_total": db.get_workout_count(user_id),
    }


@app.get("/api/settings")
def get_settings(user=Depends(current_user)):
    return _settings_payload(user["id"])


@app.put("/api/settings")
def put_settings(body: SettingsBody, user=Depends(current_user)):
    db.update_user_settings(user["id"], **body.model_dump())
    return _settings_payload(user["id"])


# ---------- optional Hevy API (Hevy Pro) ----------
class HevyKeyBody(BaseModel):
    api_key: str = Field(min_length=8, max_length=200)


@app.post("/api/hevy/connect")
def hevy_connect(body: HevyKeyBody, user=Depends(current_user)):
    client = None
    try:
        client = HevyClient(api_key=body.api_key.strip())
        client.get_workout_count()
    except Exception as exc:
        _fail(400, f"Could not connect to Hevy: {exc} The Hevy API requires Hevy Pro; free accounts can import a CSV instead.")
    finally:
        if client:
            client.close()
    db.save_hevy_connection(user["id"], encrypt_secret(body.api_key.strip()))
    return _settings_payload(user["id"])


@app.delete("/api/hevy")
def hevy_disconnect(user=Depends(current_user)):
    db.delete_hevy_connection(user["id"])
    return _settings_payload(user["id"])


@app.post("/api/hevy/sync")
def hevy_sync(user=Depends(current_user)):
    row = db.get_hevy_connection(user["id"])
    if not row:
        _fail(400, "Connect your Hevy API key in Settings first, or import a CSV.")
    client = HevyClient(api_key=decrypt_secret(row["encrypted_api_key"]))
    try:
        before = client.get_workout_count()
        workouts = client.get_all_workouts(page_size=10)
        after = client.get_workout_count()
        if before != after or len(workouts) != after:
            _fail(409, "Hevy workout count changed during sync. Please try again.")
    except HTTPException:
        raise
    except Exception as exc:
        _fail(502, f"Synchronization failed: {exc}")
    finally:
        client.close()
    result = services.import_workouts(user["id"], workouts, "api")
    db.mark_hevy_synced(user["id"])
    return result


# ---------- reports / progress ----------
@app.get("/api/reports")
def reports(user=Depends(current_user)):
    return {"reports": [
        {"id": r["id"], "type": r["report_type"], "title": r["title"], "summary": r["summary"],
         "created_at": r["created_at"], "metrics": r["report_data"].get("metrics", {}),
         "recommendations": r["report_data"].get("recommendations", []),
         "limitations": r["report_data"].get("limitations", [])}
        for r in db.get_reports(user["id"])
    ]}


@app.post("/api/reports/weekly")
def weekly_report(user=Depends(current_user)):
    workouts = db.get_all_workouts(user["id"])
    if not workouts:
        _fail(400, "Import some workouts first.")
    report = build_weekly_report(workouts, db.get_user_settings(user["id"]))
    report_id = db.save_report(user["id"], "weekly", report["title"], report["summary"], report)
    db.save_recommendations(user["id"], report_id, report["recommendations"])
    return {"ok": True}


@app.get("/api/progress")
def progress(user=Depends(current_user)):
    workouts = db.get_all_workouts(user["id"])
    summaries = WorkoutAnalyzer(workouts).get_workout_summary()
    rows = []
    for workout, summary in zip(workouts, summaries):
        rows.append({
            "id": str(workout.get("id")), "title": summary["workout"], "date": (summary["date"] or "")[:10],
            "exercise_count": summary["exercise_count"], "working_sets": summary["working_sets"],
            "volume_kg": summary["volume_kg"], "volume_lb": summary["volume_lb"],
            "duration_minutes": duration_minutes(workout),
        })
    return {"workouts": rows, "preferred_units": db.get_user_settings(user["id"])["preferred_units"]}


# ---------- optional AI coach ----------
class CoachBody(BaseModel):
    question: str = Field(min_length=1, max_length=1000)


@app.post("/api/coach")
def coach(body: CoachBody, user=Depends(current_user)):
    if not _coach_enabled():
        _fail(404, "The AI Coach isn't enabled on this server.")
    reports_ = db.get_reports(user["id"])[:10]
    context = [{"title": r["title"], "summary": r["summary"], "metrics": r["report_data"].get("metrics", {})} for r in reports_]
    try:
        return {"answer": answer_question(body.question, context, db.get_all_workouts(user["id"])[-10:])}
    except RuntimeError as exc:
        _fail(503, str(exc))


# ---------- local development only: serve the frontend from the same process ----------
_public = Path(__file__).resolve().parents[2] / "public"
if not os.getenv("VERCEL") and _public.is_dir():
    from fastapi.staticfiles import StaticFiles
    app.mount("/", StaticFiles(directory=_public, html=True), name="public")

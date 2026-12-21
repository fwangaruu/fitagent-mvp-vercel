import json
import os
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATABASE_PATH = Path(os.getenv("FITAGENT_DB_PATH", PROJECT_ROOT / "data" / "fitagent.db"))

_initialized = set()


class EmailTaken(ValueError):
    """Raised when an account already exists for an email address."""


def _now():
    return datetime.now(timezone.utc).isoformat()


def _database_url():
    """Postgres connection string when deployed; None means local SQLite."""
    return os.getenv("DATABASE_URL") or os.getenv("POSTGRES_URL") or None


def _is_postgres():
    return _database_url() is not None


class _Connection:
    """Tiny wrapper so the same SQL (written with ? placeholders) runs on SQLite and Postgres."""

    def __init__(self, raw, is_pg):
        self.raw = raw
        self.is_pg = is_pg

    def execute(self, sql, params=()):
        if self.is_pg:
            sql = sql.replace("?", "%s")
        return self.raw.execute(sql, params)

    def executemany(self, sql, rows):
        if self.is_pg:
            with self.raw.cursor() as cursor:
                cursor.executemany(sql.replace("?", "%s"), rows)
        else:
            self.raw.executemany(sql, rows)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        try:
            if exc_type:
                self.raw.rollback()
            else:
                self.raw.commit()
        finally:
            self.raw.close()
        return False


def get_connection():
    url = _database_url()
    if url:
        import psycopg
        from psycopg.rows import dict_row
        # prepare_threshold=None keeps this compatible with pooled (pgbouncer) hosts such as Neon.
        raw = psycopg.connect(url, row_factory=dict_row, prepare_threshold=None, connect_timeout=15)
        return _Connection(raw, True)
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    raw = sqlite3.connect(DATABASE_PATH, timeout=30)
    raw.row_factory = sqlite3.Row
    raw.execute("PRAGMA foreign_keys = ON")
    raw.execute("PRAGMA busy_timeout = 30000")
    return _Connection(raw, False)


def _integrity_errors():
    errors = [sqlite3.IntegrityError]
    try:
        import psycopg
        errors.append(psycopg.IntegrityError)
    except ImportError:
        pass
    return tuple(errors)


def _schema_statements(is_pg):
    real = "DOUBLE PRECISION" if is_pg else "REAL"
    email_collate = "" if is_pg else " COLLATE NOCASE"
    return [
        "CREATE INDEX IF NOT EXISTS idx_workouts_user_date ON workouts(user_id, start_time)",
        f"""CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            email TEXT NOT NULL UNIQUE{email_collate},
            display_name TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL
        )""",
        f"""CREATE TABLE IF NOT EXISTS user_settings (
            user_id TEXT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
            fitness_goal TEXT NOT NULL DEFAULT 'general_fitness',
            experience_level TEXT NOT NULL DEFAULT 'beginner',
            preferred_units TEXT NOT NULL DEFAULT 'lb',
            training_days INTEGER NOT NULL DEFAULT 3,
            target_reps INTEGER NOT NULL DEFAULT 12,
            increment_lb {real} NOT NULL DEFAULT 5,
            updated_at TEXT NOT NULL
        )""",
        """CREATE TABLE IF NOT EXISTS hevy_connections (
            user_id TEXT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
            encrypted_api_key TEXT NOT NULL,
            connected_at TEXT NOT NULL,
            last_synced_at TEXT
        )""",
        """CREATE TABLE IF NOT EXISTS reports (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            report_type TEXT NOT NULL,
            source_workout_id TEXT,
            title TEXT NOT NULL,
            summary TEXT NOT NULL,
            report_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(user_id, report_type, source_workout_id)
        )""",
        "CREATE INDEX IF NOT EXISTS idx_reports_user_created ON reports(user_id, created_at)",
        """CREATE TABLE IF NOT EXISTS recommendations (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            report_id TEXT REFERENCES reports(id) ON DELETE CASCADE,
            category TEXT NOT NULL,
            title TEXT NOT NULL,
            explanation TEXT NOT NULL,
            action TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            created_at TEXT NOT NULL
        )""",
        f"""CREATE TABLE IF NOT EXISTS recovery_logs (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            soreness INTEGER,
            sleep_hours {real},
            notes TEXT,
            created_at TEXT NOT NULL
        )""",
    ]


_WORKOUTS_TABLE = """CREATE TABLE IF NOT EXISTS workouts (
    user_id TEXT NOT NULL DEFAULT 'local',
    id TEXT NOT NULL,
    title TEXT,
    start_time TEXT,
    updated_at TEXT,
    workout_json TEXT NOT NULL,
    synced_at TEXT NOT NULL,
    PRIMARY KEY (user_id, id)
)"""


def initialize_database():
    """Create MVP tables (Postgres or SQLite). Runs once per process per database."""
    is_pg = _is_postgres()
    marker = (is_pg, _database_url() if is_pg else str(DATABASE_PATH))
    if marker in _initialized:
        return
    with get_connection() as conn:
        if is_pg:
            # Serialize concurrent cold starts so two instances don't race to create tables.
            conn.execute("SELECT pg_advisory_xact_lock(727274)")
            conn.execute(_WORKOUTS_TABLE)
        else:
            _initialize_sqlite_workouts(conn)
        for statement in _schema_statements(is_pg):
            conn.execute(statement)
    _initialized.add(marker)


def _initialize_sqlite_workouts(conn):
    """Create the workouts table, safely migrating the original single-user SQLite table."""
    conn.execute("PRAGMA journal_mode = WAL")
    existing = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='workouts'"
    ).fetchone()
    if not existing:
        conn.execute(_WORKOUTS_TABLE)
        return
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(workouts)")}
    pk_columns = [
        row["name"] for row in sorted(
            (r for r in conn.execute("PRAGMA table_info(workouts)") if r["pk"]),
            key=lambda r: r["pk"]
        )
    ]
    # Rebuild the original id-only primary key as a composite key so
    # two users can safely store the same external workout ID.
    if "user_id" not in columns or pk_columns != ["user_id", "id"]:
        conn.execute("ALTER TABLE workouts RENAME TO workouts_legacy_migration")
        conn.execute(_WORKOUTS_TABLE.replace("IF NOT EXISTS ", ""))
        legacy_cols = {
            row["name"] for row in conn.execute("PRAGMA table_info(workouts_legacy_migration)")
        }
        if {"id", "workout_json"}.issubset(legacy_cols):
            conn.execute("""
                INSERT OR IGNORE INTO workouts
                (user_id, id, title, start_time, updated_at, workout_json, synced_at)
                SELECT 'local', id, title, start_time, updated_at, workout_json, synced_at
                FROM workouts_legacy_migration
            """)
        conn.execute("DROP TABLE workouts_legacy_migration")


def create_user(email, display_name, password_hash):
    initialize_database()
    user_id = str(uuid.uuid4())
    try:
        with get_connection() as conn:
            conn.execute(
                "INSERT INTO users(id,email,display_name,password_hash,created_at) VALUES(?,?,?,?,?)",
                (user_id, email.strip().lower(), display_name.strip(), password_hash, _now())
            )
            conn.execute(
                "INSERT INTO user_settings(user_id, updated_at) VALUES(?, ?)",
                (user_id, _now())
            )
    except _integrity_errors() as exc:
        raise EmailTaken("That email is already registered.") from exc
    return user_id


def get_user_by_email(email):
    initialize_database()
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE lower(email) = lower(?)",
            (email.strip(),)
        ).fetchone()
    return dict(row) if row else None


def get_user_by_id(user_id):
    initialize_database()
    with get_connection() as conn:
        row = conn.execute("SELECT id,email,display_name,created_at FROM users WHERE id=?", (user_id,)).fetchone()
    return dict(row) if row else None


def get_user_settings(user_id):
    initialize_database()
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM user_settings WHERE user_id=?", (user_id,)).fetchone()
    return dict(row) if row else None


def update_user_settings(user_id, **settings):
    allowed = {"fitness_goal", "experience_level", "preferred_units", "training_days", "target_reps", "increment_lb"}
    values = {k: v for k, v in settings.items() if k in allowed}
    if not values:
        return
    values["updated_at"] = _now()
    assignments = ", ".join(f"{key}=?" for key in values)
    with get_connection() as conn:
        conn.execute(
            f"UPDATE user_settings SET {assignments} WHERE user_id=?",
            (*values.values(), user_id)
        )


def save_hevy_connection(user_id, encrypted_api_key):
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO hevy_connections(user_id, encrypted_api_key, connected_at, last_synced_at)
            VALUES(?,?,?,NULL)
            ON CONFLICT(user_id) DO UPDATE SET
                encrypted_api_key=excluded.encrypted_api_key,
                connected_at=excluded.connected_at
        """, (user_id, encrypted_api_key, _now()))


def get_hevy_connection(user_id):
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM hevy_connections WHERE user_id=?", (user_id,)).fetchone()
    return dict(row) if row else None


def mark_hevy_synced(user_id):
    with get_connection() as conn:
        conn.execute("UPDATE hevy_connections SET last_synced_at=? WHERE user_id=?", (_now(), user_id))


def save_workouts(workouts, user_id="local"):
    if not isinstance(workouts, list):
        raise TypeError("Workouts must be provided as a list.")
    initialize_database()
    synced_at = _now()
    rows = []
    for workout in workouts:
        workout_id = workout.get("id")
        if not workout_id:
            raise ValueError("A workout is missing its ID. Cannot save it.")
        rows.append((
            user_id, str(workout_id), workout.get("title"),
            workout.get("start_time"), workout.get("updated_at"),
            json.dumps(workout), synced_at
        ))
    with get_connection() as conn:
        conn.executemany("""
            INSERT INTO workouts(user_id,id,title,start_time,updated_at,workout_json,synced_at)
            VALUES(?,?,?,?,?,?,?)
            ON CONFLICT(user_id,id) DO UPDATE SET
                title=excluded.title,
                start_time=excluded.start_time,
                updated_at=excluded.updated_at,
                workout_json=excluded.workout_json,
                synced_at=excluded.synced_at
        """, rows)


def get_all_workouts(user_id="local"):
    initialize_database()
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT workout_json FROM workouts WHERE user_id=? ORDER BY start_time ASC",
            (user_id,)
        ).fetchall()
    return [json.loads(row["workout_json"]) for row in rows]


def get_workout_count(user_id="local"):
    initialize_database()
    with get_connection() as conn:
        row = conn.execute("SELECT COUNT(*) AS total FROM workouts WHERE user_id=?", (user_id,)).fetchone()
    return row["total"]


def get_workout_ids(user_id):
    with get_connection() as conn:
        rows = conn.execute("SELECT id FROM workouts WHERE user_id=?", (user_id,)).fetchall()
    return {row["id"] for row in rows}


def save_report(user_id, report_type, title, summary, report_data, source_workout_id=None):
    report_id = str(uuid.uuid4())
    created_at = _now()
    with get_connection() as conn:
        if source_workout_id is not None:
            existing = conn.execute(
                "SELECT id FROM reports WHERE user_id=? AND report_type=? AND source_workout_id=?",
                (user_id, report_type, str(source_workout_id))
            ).fetchone()
            if existing:
                conn.execute(
                    "UPDATE reports SET title=?, summary=?, report_json=?, created_at=? WHERE id=?",
                    (title, summary, json.dumps(report_data), created_at, existing["id"])
                )
                return existing["id"]
        conn.execute("""
            INSERT INTO reports(id,user_id,report_type,source_workout_id,title,summary,report_json,created_at)
            VALUES(?,?,?,?,?,?,?,?)
        """, (report_id, user_id, report_type, str(source_workout_id) if source_workout_id else None,
              title, summary, json.dumps(report_data), created_at))
    return report_id


def get_reports(user_id, limit=50):
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM reports WHERE user_id=? ORDER BY created_at DESC LIMIT ?",
            (user_id, limit)
        ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["report_data"] = json.loads(item.pop("report_json"))
        result.append(item)
    return result


def save_recommendations(user_id, report_id, recommendations):
    with get_connection() as conn:
        for rec in recommendations:
            conn.execute("""
                INSERT INTO recommendations(id,user_id,report_id,category,title,explanation,action,status,created_at)
                VALUES(?,?,?,?,?,?,?,'open',?)
            """, (str(uuid.uuid4()), user_id, report_id, rec["category"], rec["title"],
                  rec["explanation"], rec["action"], _now()))


def get_recommendations(user_id, limit=30):
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM recommendations WHERE user_id=? ORDER BY created_at DESC LIMIT ?",
            (user_id, limit)
        ).fetchall()
    return [dict(row) for row in rows]


def save_recovery_log(user_id, soreness=None, sleep_hours=None, notes=None):
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO recovery_logs(id,user_id,soreness,sleep_hours,notes,created_at) VALUES(?,?,?,?,?,?)",
            (str(uuid.uuid4()), user_id, soreness, sleep_hours, notes, _now())
        )


def get_recovery_logs(user_id, limit=30):
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM recovery_logs WHERE user_id=? ORDER BY created_at DESC LIMIT ?",
            (user_id, limit)
        ).fetchall()
    return [dict(row) for row in rows]


def delete_hevy_connection(user_id):
    initialize_database()
    with get_connection() as conn:
        conn.execute("DELETE FROM hevy_connections WHERE user_id=?", (user_id,))


def delete_workouts_by_prefix(user_id, id_prefix):
    """Remove a user's workouts whose ID starts with a prefix (e.g. 'sample-' or 'csv-')."""
    initialize_database()
    with get_connection() as conn:
        conn.execute(
            "DELETE FROM workouts WHERE user_id=? AND id LIKE ?",
            (user_id, id_prefix.replace("%", "") + "%")
        )


def delete_workouts(user_id, workout_ids):
    initialize_database()
    ids = [str(i) for i in workout_ids]
    if not ids:
        return
    with get_connection() as conn:
        conn.executemany("DELETE FROM workouts WHERE user_id=? AND id=?", [(user_id, i) for i in ids])


def delete_all_user_data(user_id):
    """Delete a user's workouts, reports and recommendations (the account itself is kept)."""
    initialize_database()
    with get_connection() as conn:
        conn.execute("DELETE FROM recommendations WHERE user_id=?", (user_id,))
        conn.execute("DELETE FROM reports WHERE user_id=?", (user_id,))
        conn.execute("DELETE FROM workouts WHERE user_id=?", (user_id,))

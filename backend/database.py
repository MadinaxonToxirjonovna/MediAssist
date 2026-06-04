"""
SQLite persistence layer.

Tables (created lazily on app startup):
    predictions    - history of every diagnosis the user runs
    medications    - meds with dose, time-of-day, days-of-week
    appointments   - doctor visits with date/time, location, doctor name
    chat_messages  - doctor-chat history (AI or real doctor)
    uploads        - reference to user-uploaded image / file blobs

Users are identified by an opaque `user_id` (UUID) that the browser stores in
localStorage. No login yet — this is the partition key for all per-user rows.
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

DB_PATH = Path(
    os.environ.get(
        "DB_PATH",
        str(Path(__file__).resolve().parent.parent / "data" / "app.db"),
    )
)

_lock = threading.Lock()


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


_conn: sqlite3.Connection | None = None


def get_conn() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        _conn = _connect()
    return _conn


@contextmanager
def cursor() -> Iterator[sqlite3.Cursor]:
    """Thread-safe cursor. Serializes writes; reads are fine concurrently."""
    conn = get_conn()
    with _lock:
        cur = conn.cursor()
        try:
            yield cur
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            cur.close()


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    name          TEXT,
    role          TEXT NOT NULL DEFAULT 'user',   -- 'user' | 'doctor' | 'admin'
    created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);

CREATE TABLE IF NOT EXISTS questions (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id       TEXT NOT NULL,
    question      TEXT NOT NULL,
    ai_answer     TEXT,                            -- JSON {uz,en,ru} or NULL
    status        TEXT NOT NULL DEFAULT 'pending', -- 'ai' | 'pending' | 'doctor'
    doctor_answer TEXT,
    answered_by   TEXT,
    topic         TEXT,                            -- specialty key, e.g. 'cardiologist'
    created_at    TEXT NOT NULL DEFAULT (datetime('now')),
    answered_at   TEXT
);
CREATE INDEX IF NOT EXISTS idx_questions_user ON questions(user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_questions_status ON questions(status, created_at);

CREATE TABLE IF NOT EXISTS predictions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     TEXT NOT NULL,
    created_at  TEXT NOT NULL DEFAULT (datetime('now')),
    kind        TEXT NOT NULL,            -- 'diabetes' | 'general' | 'image'
    inputs      TEXT NOT NULL,            -- JSON of submitted features / symptoms
    result      TEXT NOT NULL             -- JSON of model/AI response
);
CREATE INDEX IF NOT EXISTS idx_predictions_user ON predictions(user_id, created_at DESC);

CREATE TABLE IF NOT EXISTS medications (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     TEXT NOT NULL,
    name        TEXT NOT NULL,
    dose        TEXT,                     -- e.g. "500 mg"
    times       TEXT NOT NULL,            -- JSON list of "HH:MM" strings
    days_of_week TEXT NOT NULL DEFAULT '[0,1,2,3,4,5,6]', -- JSON list, Mon=0
    start_date  TEXT,                     -- ISO date
    end_date    TEXT,
    notes       TEXT,
    active      INTEGER NOT NULL DEFAULT 1,
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_medications_user ON medications(user_id, active);

CREATE TABLE IF NOT EXISTS appointments (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     TEXT NOT NULL,
    doctor_name TEXT NOT NULL,
    specialty   TEXT,
    location    TEXT,
    when_at     TEXT NOT NULL,            -- ISO datetime
    notes       TEXT,
    notified    INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_appointments_user ON appointments(user_id, when_at);

CREATE TABLE IF NOT EXISTS chat_messages (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     TEXT NOT NULL,
    role        TEXT NOT NULL,            -- 'user' | 'assistant' | 'doctor'
    content     TEXT NOT NULL,
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_chat_user ON chat_messages(user_id, created_at);

CREATE TABLE IF NOT EXISTS uploads (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     TEXT NOT NULL,
    filename    TEXT NOT NULL,
    mime        TEXT NOT NULL,
    size_bytes  INTEGER NOT NULL,
    path        TEXT NOT NULL,
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


def init_db() -> None:
    with cursor() as cur:
        cur.executescript(SCHEMA)
    _migrate()


def _migrate() -> None:
    """Lightweight, idempotent column additions for existing databases."""
    with cursor() as cur:
        cur.execute("PRAGMA table_info(users)")
        cols = {r["name"] for r in cur.fetchall()}
        if "specialty" not in cols:
            cur.execute("ALTER TABLE users ADD COLUMN specialty TEXT")

        cur.execute("PRAGMA table_info(questions)")
        qcols = {r["name"] for r in cur.fetchall()}
        if "topic" not in qcols:
            cur.execute("ALTER TABLE questions ADD COLUMN topic TEXT")


def ensure_admin() -> None:
    """Seed a prototype admin account if no admin exists.

    Credentials are configurable via env (ADMIN_EMAIL / ADMIN_PASSWORD);
    defaults are printed loudly so the operator can change them.
    """
    import os

    from backend import auth  # local import to avoid circular import at module load

    with cursor() as cur:
        cur.execute("SELECT COUNT(*) AS n FROM users WHERE role = 'admin'")
        if cur.fetchone()["n"] > 0:
            return

        email = os.environ.get("ADMIN_EMAIL", "admin@mediassist.uz").strip().lower()
        password = os.environ.get("ADMIN_PASSWORD", "admin123")
        cur.execute(
            "INSERT OR IGNORE INTO users(email, password_hash, name, role) "
            "VALUES (?, ?, 'Administrator', 'admin')",
            (email, auth.hash_password(password)),
        )

    print(
        "\n" + "=" * 60 +
        f"\n[admin] Prototype admin created:\n"
        f"        email:    {email}\n"
        f"        password: {password}\n"
        f"        >>> CHANGE THIS in production (ADMIN_EMAIL/ADMIN_PASSWORD env).\n"
        + "=" * 60 + "\n"
    )


# ---------- small helpers ----------


def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    return dict(row) if row else None


def dump_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def load_json(value: str | None, default: Any = None) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return default

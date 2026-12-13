"""账户、会话和行程的 SQLite 存储。"""

import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from .config import get_settings
from .models.schemas import TripPlan

TRIP_COLUMNS = "id, city, start_date, end_date, created_at"
PAGE_SIZE = 20


def database_path() -> Path:
    path = get_settings().database_path
    return Path(__file__).resolve().parents[1] / path


@contextmanager
def database():
    with closing(sqlite3.connect(database_path(), timeout=10)) as connection:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        with connection:
            yield connection


def init_database():
    database_path().parent.mkdir(parents=True, exist_ok=True)
    with database() as connection:
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'admin')),
                is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
                created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
            );
            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                expires_at INTEGER NOT NULL
            );
            CREATE INDEX IF NOT EXISTS sessions_user ON sessions(user_id);
            CREATE TABLE IF NOT EXISTS trips (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                city TEXT NOT NULL,
                start_date TEXT NOT NULL,
                end_date TEXT NOT NULL,
                plan_json TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
            );
            CREATE INDEX IF NOT EXISTS trips_user_id ON trips(user_id, id DESC);
            CREATE TABLE IF NOT EXISTS auth_attempts (
                action TEXT NOT NULL,
                source TEXT NOT NULL,
                window_start INTEGER NOT NULL,
                attempts INTEGER NOT NULL,
                PRIMARY KEY (action, source)
            );
        """)


def trip_values(plan: TripPlan):
    return plan.city, plan.start_date, plan.end_date, plan.model_dump_json()


def page_result(rows):
    return {"items": [dict(row) for row in rows[:PAGE_SIZE]], "has_more": len(rows) > PAGE_SIZE}

"""SQLite database for storing Pomodoro session history."""

import sqlite3
from datetime import datetime, timedelta
from pathlib import Path


def get_db_path() -> Path:
    """Return the path to the SQLite database file."""
    data_dir = Path.home() / ".pomodoro"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir / "pomodoro.db"


def get_connection() -> sqlite3.Connection:
    """Open and return a database connection with row_factory set."""
    conn = sqlite3.connect(str(get_db_path()))
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create the sessions table if it does not exist."""
    conn = get_connection()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                date      TEXT    NOT NULL,
                type      TEXT    NOT NULL,
                duration  INTEGER NOT NULL,
                completed INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        conn.commit()
    finally:
        conn.close()


def save_session(
    session_type: str,
    duration_seconds: int,
    completed: bool,
    date: str | None = None,
) -> int:
    """
    Insert a session row and return the new row id.

    Parameters
    ----------
    session_type:
        One of ``"work"``, ``"short_break"``, or ``"long_break"``.
    duration_seconds:
        How many seconds were actually spent in this session.
    completed:
        ``True`` if the session ran to completion.
    date:
        ISO-8601 date string (``YYYY-MM-DD``).  Defaults to today.
    """
    if date is None:
        date = datetime.now().strftime("%Y-%m-%d")

    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT INTO sessions (date, type, duration, completed) VALUES (?, ?, ?, ?)",
            (date, session_type, duration_seconds, int(completed)),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def fetch_recent_sessions(limit: int = 10) -> list[sqlite3.Row]:
    """Return the *limit* most recent session rows (newest first)."""
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM sessions ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return rows
    finally:
        conn.close()


def fetch_daily_stats(date: str | None = None) -> dict:
    """
    Return stats for a given day.

    Returns a dict with keys:
    ``work_sessions``, ``completed_work``, ``total_focus_seconds``.
    """
    if date is None:
        date = datetime.now().strftime("%Y-%m-%d")

    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT
                COUNT(*)                                        AS work_sessions,
                SUM(CASE WHEN completed = 1 THEN 1 ELSE 0 END) AS completed_work,
                SUM(CASE WHEN type = 'work' THEN duration ELSE 0 END) AS total_focus_seconds
            FROM sessions
            WHERE date = ? AND type = 'work'
            """,
            (date,),
        ).fetchone()
        return {
            "work_sessions": row["work_sessions"] or 0,
            "completed_work": row["completed_work"] or 0,
            "total_focus_seconds": row["total_focus_seconds"] or 0,
        }
    finally:
        conn.close()


def fetch_weekly_stats(start_date: str | None = None) -> dict:
    """
    Return stats for the 7 days starting from *start_date* (inclusive).

    Defaults to the Monday of the current ISO week.
    """
    if start_date is None:
        today = datetime.now()
        # Monday of current week
        monday = today - timedelta(days=today.weekday())
        start_date = monday.strftime("%Y-%m-%d")

    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT
                COUNT(*)                                        AS work_sessions,
                SUM(CASE WHEN completed = 1 THEN 1 ELSE 0 END) AS completed_work,
                SUM(CASE WHEN type = 'work' THEN duration ELSE 0 END) AS total_focus_seconds
            FROM sessions
            WHERE date >= ? AND type = 'work'
            """,
            (start_date,),
        ).fetchone()
        return {
            "work_sessions": row["work_sessions"] or 0,
            "completed_work": row["completed_work"] or 0,
            "total_focus_seconds": row["total_focus_seconds"] or 0,
        }
    finally:
        conn.close()

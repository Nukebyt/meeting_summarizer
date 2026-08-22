"""SQLite persistence layer for meetings: transcript, summary, and action items."""

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path(__file__).parent / "meetings.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS meetings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    filename TEXT NOT NULL,
    uploaded_at TEXT NOT NULL,
    transcript TEXT,
    summary TEXT,
    key_decisions TEXT,
    action_items TEXT,
    status TEXT NOT NULL DEFAULT 'processing'
)
"""


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.execute(SCHEMA)


def create_meeting(filename: str) -> int:
    with get_connection() as conn:
        cursor = conn.execute(
            "INSERT INTO meetings (filename, uploaded_at, status) VALUES (?, ?, 'processing')",
            (filename, datetime.now(timezone.utc).isoformat()),
        )
        return cursor.lastrowid


def update_meeting(
    meeting_id: int,
    transcript: str | None = None,
    summary: str | None = None,
    key_decisions: list | None = None,
    action_items: list | None = None,
    status: str | None = None,
) -> None:
    fields = {}
    if transcript is not None:
        fields["transcript"] = transcript
    if summary is not None:
        fields["summary"] = summary
    if key_decisions is not None:
        fields["key_decisions"] = json.dumps(key_decisions)
    if action_items is not None:
        fields["action_items"] = json.dumps(action_items)
    if status is not None:
        fields["status"] = status

    if not fields:
        return

    set_clause = ", ".join(f"{col} = ?" for col in fields)
    with get_connection() as conn:
        conn.execute(
            f"UPDATE meetings SET {set_clause} WHERE id = ?",
            (*fields.values(), meeting_id),
        )


def _row_to_dict(row: sqlite3.Row) -> dict:
    data = dict(row)
    data["key_decisions"] = json.loads(data["key_decisions"]) if data["key_decisions"] else []
    data["action_items"] = json.loads(data["action_items"]) if data["action_items"] else []
    return data


def get_meeting(meeting_id: int) -> dict | None:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM meetings WHERE id = ?", (meeting_id,)).fetchone()
    return _row_to_dict(row) if row else None


def delete_meeting(meeting_id: int) -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM meetings WHERE id = ?", (meeting_id,))


def list_meetings() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM meetings ORDER BY id DESC").fetchall()
    return [_row_to_dict(row) for row in rows]

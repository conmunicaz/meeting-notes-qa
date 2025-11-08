import sqlite3
from contextlib import contextmanager
from typing import Any, Dict, List, Optional, Tuple

from .config import DB_PATH

def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

@contextmanager
def db():
    conn = _connect()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()

def init_db():
    with db() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS meetings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                kind TEXT,
                date TEXT,
                language TEXT,
                participants_text TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS transcripts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                meeting_id INTEGER NOT NULL,
                text TEXT NOT NULL,
                FOREIGN KEY(meeting_id) REFERENCES meetings(id) ON DELETE CASCADE
            );
            CREATE TABLE IF NOT EXISTS summaries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                meeting_id INTEGER NOT NULL,
                tl_dr TEXT,
                key_points_json TEXT,
                actions_json TEXT,
                decisions_json TEXT,
                risks_json TEXT,
                FOREIGN KEY(meeting_id) REFERENCES meetings(id) ON DELETE CASCADE
            );
            CREATE TABLE IF NOT EXISTS metadata (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                meeting_id INTEGER NOT NULL,
                json_text TEXT,
                FOREIGN KEY(meeting_id) REFERENCES meetings(id) ON DELETE CASCADE
            );
            """
        )

def add_meeting(title: str, kind: str, date: str, language: str, participants_text: str, transcript_text: str) -> int:
    with db() as conn:
        cur = conn.execute(
            "INSERT INTO meetings (title, kind, date, language, participants_text) VALUES (?, ?, ?, ?, ?)",
            (title, kind, date, language, participants_text),
        )
        meeting_id = cur.lastrowid
        conn.execute(
            "INSERT INTO transcripts (meeting_id, text) VALUES (?, ?)",
            (meeting_id, transcript_text),
        )
        return meeting_id

def list_meetings() -> List[sqlite3.Row]:
    with db() as conn:
        return list(conn.execute("SELECT * FROM meetings ORDER BY date DESC, id DESC"))

def get_meeting(meeting_id: int) -> Optional[sqlite3.Row]:
    with db() as conn:
        cur = conn.execute("SELECT * FROM meetings WHERE id = ?", (meeting_id,))
        return cur.fetchone()

def get_transcript(meeting_id: int) -> Optional[str]:
    with db() as conn:
        cur = conn.execute("SELECT text FROM transcripts WHERE meeting_id = ?", (meeting_id,))
        row = cur.fetchone()
        return row["text"] if row else None

def update_meeting(meeting_id: int, title: str, kind: str, date: str, participants_text: str):
    with db() as conn:
        conn.execute(
            "UPDATE meetings SET title=?, kind=?, date=?, participants_text=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
            (title, kind, date, participants_text, meeting_id),
        )

def delete_meeting(meeting_id: int):
    with db() as conn:
        conn.execute("DELETE FROM meetings WHERE id=?", (meeting_id,))

def save_summary(
    meeting_id: int,
    tl_dr: str,
    key_points_json: str,
    actions_json: str,
    decisions_json: str,
    risks_json: str,
):
    with db() as conn:
        # Upsert simple: delete old then insert
        conn.execute("DELETE FROM summaries WHERE meeting_id=?", (meeting_id,))
        conn.execute(
            """
            INSERT INTO summaries (meeting_id, tl_dr, key_points_json, actions_json, decisions_json, risks_json)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (meeting_id, tl_dr, key_points_json, actions_json, decisions_json, risks_json),
        )

def save_metadata(meeting_id: int, json_text: str):
    with db() as conn:
        conn.execute("DELETE FROM metadata WHERE meeting_id=?", (meeting_id,))
        conn.execute(
            "INSERT INTO metadata (meeting_id, json_text) VALUES (?, ?)",
            (meeting_id, json_text),
        )

def get_summary(meeting_id: int) -> Optional[sqlite3.Row]:
    with db() as conn:
        cur = conn.execute("SELECT * FROM summaries WHERE meeting_id=?", (meeting_id,))
        return cur.fetchone()

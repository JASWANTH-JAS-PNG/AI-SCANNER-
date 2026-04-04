import sqlite3
from datetime import datetime

from AI_QR_Scanner.config import DB_PATH


def init_db() -> None:
    """Create the scans table if it doesn't already exist."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS scans (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                data       TEXT NOT NULL,
                scanned_at DATETIME NOT NULL
            )
            """
        )
        conn.commit()


def save_scan(data: str) -> None:
    """Persist a single scan record."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT INTO scans (data, scanned_at) VALUES (?, ?)",
            (data, datetime.now().isoformat(timespec="seconds")),
        )
        conn.commit()


def get_all_scans() -> list[tuple]:
    """Return all scan records ordered by most recent first."""
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.execute(
            "SELECT id, data, scanned_at FROM scans ORDER BY scanned_at DESC"
        )
        return cursor.fetchall()

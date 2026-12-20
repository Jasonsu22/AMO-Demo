"""Conversation log + diaries in SQLite (data/amo.db). Every chat turn is stored here;
the morning diary job reads from it. Schema is deliberately tiny so it ports to Postgres."""
from __future__ import annotations

import json
import sqlite3
import threading
import time
import uuid
from datetime import datetime, timedelta

from .config import SETTINGS

_LOCK = threading.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
  id TEXT PRIMARY KEY, started_at REAL, device TEXT, stack TEXT);
CREATE TABLE IF NOT EXISTS turns (
  id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT, ts REAL, role TEXT,
  text TEXT, lang TEXT, stack TEXT, timings TEXT);
CREATE TABLE IF NOT EXISTS diaries (
  id INTEGER PRIMARY KEY AUTOINCREMENT, night TEXT, created_at REAL, stack TEXT,
  session_ids TEXT, entry TEXT);
CREATE INDEX IF NOT EXISTS turns_session ON turns(session_id);
CREATE INDEX IF NOT EXISTS turns_ts ON turns(ts);
"""


def _conn() -> sqlite3.Connection:
    SETTINGS.db_path.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(SETTINGS.db_path, check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.executescript(SCHEMA)
    return c


_DB = _conn()


def new_session(device: str = "web-sim", stack: str = "") -> str:
    sid = datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
    with _LOCK:
        _DB.execute("INSERT INTO sessions VALUES (?,?,?,?)", (sid, time.time(), device, stack))
        _DB.commit()
    return sid


def add_turn(session_id: str, role: str, text: str, lang: str = "", stack: str = "", timings: dict | None = None):
    with _LOCK:
        _DB.execute(
            "INSERT INTO turns (session_id, ts, role, text, lang, stack, timings) VALUES (?,?,?,?,?,?,?)",
            (session_id, time.time(), role, text, lang, stack, json.dumps(timings or {})),
        )
        _DB.commit()


def session_exists(session_id: str) -> bool:
    return _DB.execute("SELECT 1 FROM sessions WHERE id=?", (session_id,)).fetchone() is not None


def session_turns(session_id: str) -> list[dict]:
    rows = _DB.execute("SELECT * FROM turns WHERE session_id=? ORDER BY ts", (session_id,)).fetchall()
    return [dict(r) for r in rows]


def said_before(session_id: str, days: int = 7, limit: int = 12) -> list[str]:
    """What the user said in other recent conversations, oldest first."""
    rows = _DB.execute("SELECT text FROM turns WHERE role='user' AND session_id<>? AND ts>? ORDER BY ts DESC LIMIT ?",
                       (session_id, time.time() - days * 86400, limit)).fetchall()
    return [r["text"][:80] for r in reversed(rows)]


def clear() -> None:
    with _LOCK:
        for table in ("turns", "diaries", "sessions"):
            _DB.execute(f"DELETE FROM {table}")
        _DB.commit()


def night_bounds(night: str) -> tuple[float, float]:
    """A 'night' = 12:00 on that date until 12:00 next day (covers after-midnight chats)."""
    d = datetime.strptime(night, "%Y-%m-%d")
    start = d.replace(hour=12)
    return start.timestamp(), (start + timedelta(days=1)).timestamp()


def night_turns(night: str) -> list[dict]:
    a, b = night_bounds(night)
    rows = _DB.execute("SELECT * FROM turns WHERE ts>=? AND ts<? ORDER BY ts", (a, b)).fetchall()
    return [dict(r) for r in rows]


def current_night() -> str:
    now = datetime.now()
    return (now if now.hour >= 12 else now - timedelta(days=1)).strftime("%Y-%m-%d")


def save_diary(night: str, entry: dict, stack: str, session_ids: list[str]) -> int:
    with _LOCK:
        cur = _DB.execute(
            "INSERT INTO diaries (night, created_at, stack, session_ids, entry) VALUES (?,?,?,?,?)",
            (night, time.time(), stack, json.dumps(session_ids), json.dumps(entry, ensure_ascii=False)),
        )
        _DB.commit()
        return cur.lastrowid


def list_diaries(limit: int = 30) -> list[dict]:
    rows = _DB.execute("SELECT * FROM diaries ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["entry"] = json.loads(d["entry"])
        out.append(d)
    return out

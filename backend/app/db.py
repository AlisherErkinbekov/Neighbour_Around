"""Хранилище на SQLite (встроено в Python, отдельный сервер не нужен).

Путь к файлу базы задаётся переменной окружения DATABASE_PATH,
по умолчанию — backend/data.db.
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

DEFAULT_PATH = Path(__file__).resolve().parents[1] / "data.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS volunteers (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    token       TEXT    NOT NULL UNIQUE,
    name        TEXT    NOT NULL,
    phone       TEXT    NOT NULL,
    districts   TEXT    NOT NULL,          -- JSON: ["len","okt"]
    help        TEXT    NOT NULL,          -- JSON: ["food","meds"]
    days        TEXT    NOT NULL,          -- JSON: 7 x {on,from,to}
    lang        TEXT    NOT NULL DEFAULT 'ru',
    created_at  INTEGER NOT NULL,          -- мс с 1970 (как Date.now())
    updated_at  INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS calls (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at   INTEGER NOT NULL,
    name         TEXT    NOT NULL,
    phone        TEXT    NOT NULL,
    category     TEXT    NOT NULL,         -- pens | inv
    district     TEXT,                     -- len | okt | sve | per
    place        TEXT,                     -- микрорайон / ориентир
    address      TEXT    NOT NULL DEFAULT '',
    need         TEXT    NOT NULL,
    urgent       INTEGER NOT NULL DEFAULT 0,
    lat          REAL,
    lon          REAL,
    approx       TEXT    NOT NULL DEFAULT 'pl', -- pl: по микрорайону, pick: отмечено точно
    status       TEXT    NOT NULL DEFAULT 'new', -- new | work | done
    volunteer    TEXT,
    volunteer_id INTEGER REFERENCES volunteers(id) ON DELETE SET NULL,
    done_at      INTEGER
);
CREATE INDEX IF NOT EXISTS calls_status ON calls(status);
"""

_lock = threading.Lock()


def db_path() -> str:
    return os.environ.get("DATABASE_PATH", str(DEFAULT_PATH))


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(db_path(), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def tx() -> Iterator[sqlite3.Connection]:
    """Транзакция: всё или ничего. Запись — по одной за раз."""
    with _lock:
        conn = connect()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def init_db() -> None:
    with tx() as conn:
        conn.executescript(SCHEMA)


def row_to_call(r: sqlite3.Row) -> dict:
    return {
        "id": r["id"],
        "created_at": r["created_at"],
        "name": r["name"],
        "phone": r["phone"],
        "category": r["category"],
        "district": r["district"],
        "place": r["place"],
        "address": r["address"],
        "need": r["need"],
        "urgent": bool(r["urgent"]),
        "lat": r["lat"],
        "lon": r["lon"],
        "approx": r["approx"],
        "status": r["status"],
        "volunteer": r["volunteer"],
        "done_at": r["done_at"],
    }


def row_to_volunteer(r: sqlite3.Row) -> dict:
    return {
        "id": r["id"],
        "name": r["name"],
        "phone": r["phone"],
        "districts": json.loads(r["districts"]),
        "help": json.loads(r["help"]),
        "days": json.loads(r["days"]),
        "lang": r["lang"],
        "created_at": r["created_at"],
    }

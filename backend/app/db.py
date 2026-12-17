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
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    token          TEXT    NOT NULL UNIQUE,
    name           TEXT    NOT NULL,
    phone          TEXT    NOT NULL,
    districts      TEXT    NOT NULL,          -- JSON: ["len","okt"]
    help           TEXT    NOT NULL,          -- JSON: ["food","meds"]
    days           TEXT    NOT NULL,          -- JSON: 7 x {on,from,to}
    lang           TEXT    NOT NULL DEFAULT 'ru',
    team           TEXT,                      -- вуз, школа или команда
    status         TEXT    NOT NULL DEFAULT 'new', -- new → trained → review → verified | rejected
    training_score INTEGER,
    id_photo       TEXT,                      -- фото документа до проверки, потом удаляется
    verified_at    INTEGER,
    created_at     INTEGER NOT NULL,          -- мс с 1970 (как Date.now())
    updated_at     INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS recipients (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    token          TEXT    NOT NULL UNIQUE,
    name           TEXT    NOT NULL,
    phone          TEXT    NOT NULL,
    gender         TEXT    NOT NULL,          -- m | f (из ПИН)
    birth          TEXT    NOT NULL,          -- ГГГГ-ММ-ДД (из ПИН)
    pin_last4      TEXT    NOT NULL,          -- полный ПИН не храним
    pensioner      INTEGER NOT NULL DEFAULT 0,
    disability     INTEGER,                   -- группа 1, 2, 3 или NULL
    doc_photo      TEXT,                      -- фото справки до проверки, потом удаляется
    district       TEXT    NOT NULL,
    place          TEXT,
    address        TEXT    NOT NULL DEFAULT '',
    lat            REAL,
    lon            REAL,
    trusted_name   TEXT,
    trusted_phone  TEXT,
    registered_by  TEXT    NOT NULL DEFAULT 'self', -- self | relative | operator
    verify         TEXT    NOT NULL DEFAULT 'none', -- none | call | doc
    status         TEXT    NOT NULL DEFAULT 'pending', -- pending | verified | rejected
    created_at     INTEGER NOT NULL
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
    done_at      INTEGER,
    recipient_id INTEGER REFERENCES recipients(id) ON DELETE SET NULL,
    verify       TEXT    NOT NULL DEFAULT 'none', -- уровень доверия к человеку: none | call | doc
    thanks       INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS calls_status ON calls(status);

CREATE TABLE IF NOT EXISTS leads (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    kind        TEXT    NOT NULL,          -- family | company | gov
    name        TEXT    NOT NULL,
    contact     TEXT    NOT NULL,
    org         TEXT,
    message     TEXT    NOT NULL DEFAULT '',
    created_at  INTEGER NOT NULL
);
"""

# Колонки, которых не было в первой версии: добавляются в уже существующую базу.
MIGRATIONS = {
    "volunteers": {
        "team": "TEXT",
        "status": "TEXT NOT NULL DEFAULT 'new'",
        "training_score": "INTEGER",
        "id_photo": "TEXT",
        "verified_at": "INTEGER",
        "pw": "TEXT",
    },
    "recipients": {
        "pw": "TEXT",
    },
    "calls": {
        "recipient_id": "INTEGER",
        "verify": "TEXT NOT NULL DEFAULT 'none'",
        "thanks": "INTEGER NOT NULL DEFAULT 0",
    },
}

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
        for table, cols in MIGRATIONS.items():
            have = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})")}
            for col, ddl in cols.items():
                if col not in have:
                    conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")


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
        "verify": r["verify"],
        "thanks": bool(r["thanks"]),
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
        "team": r["team"],
        "status": r["status"],
        "training_score": r["training_score"],
        "has_photo": bool(r["id_photo"]),
        "has_pw": bool(r["pw"]),
        "created_at": r["created_at"],
    }


def row_to_recipient(r: sqlite3.Row, private: bool = False) -> dict:
    d = {
        "id": r["id"],
        "name": r["name"],
        "phone": r["phone"],
        "gender": r["gender"],
        "birth": r["birth"],
        "pensioner": bool(r["pensioner"]),
        "disability": r["disability"],
        "district": r["district"],
        "place": r["place"],
        "address": r["address"],
        "lat": r["lat"],
        "lon": r["lon"],
        "trusted_name": r["trusted_name"],
        "trusted_phone": r["trusted_phone"],
        "registered_by": r["registered_by"],
        "has_pw": bool(r["pw"]),
        "verify": r["verify"],
        "status": r["status"],
        "has_photo": bool(r["doc_photo"]),
        "created_at": r["created_at"],
    }
    if private:
        d["pin_last4"] = r["pin_last4"]
    return d

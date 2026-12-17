"""Кто делает запрос: волонтёр, нуждающийся, координатор или оператор.

Волонтёр и нуждающийся при регистрации получают секретный токен и присылают его
в заголовках X-Volunteer-Token / X-Recipient-Token. Координатор входит по паролю
(переменная окружения COORDINATOR_PASSWORD) и присылает его в X-Coordinator-Key.
"""

from __future__ import annotations

import os
import secrets
import time

from fastapi import Header, HTTPException

from . import db

DEMO_PASSWORD = "coordinator-demo"


def now_ms() -> int:
    return int(time.time() * 1000)


def coord_password() -> str:
    return os.environ.get("COORDINATOR_PASSWORD") or DEMO_PASSWORD


def is_coordinator(key: str | None) -> bool:
    return bool(key) and secrets.compare_digest(key, coord_password())


def is_operator(key: str | None) -> bool:
    op = os.environ.get("OPERATOR_KEY")
    return bool(op and key) and secrets.compare_digest(key, op)


def coordinator(x_coordinator_key: str | None = Header(None)) -> bool:
    if not is_coordinator(x_coordinator_key):
        raise HTTPException(401, "Неверный пароль координатора.")
    return True


def current_volunteer(x_volunteer_token: str | None = Header(None)) -> dict:
    if not x_volunteer_token:
        raise HTTPException(401, "Нужно зарегистрироваться как волонтёр.")
    with db.tx() as conn:
        r = conn.execute("SELECT * FROM volunteers WHERE token = ?", (x_volunteer_token,)).fetchone()
    if not r:
        raise HTTPException(401, "Профиль не найден. Зарегистрируйтесь заново.")
    return db.row_to_volunteer(r)


def current_recipient(x_recipient_token: str | None = Header(None)) -> dict:
    if not x_recipient_token:
        raise HTTPException(401, "Сначала зарегистрируйтесь.")
    with db.tx() as conn:
        r = conn.execute("SELECT * FROM recipients WHERE token = ?", (x_recipient_token,)).fetchone()
    if not r:
        raise HTTPException(401, "Профиль не найден. Зарегистрируйтесь заново.")
    return db.row_to_recipient(r)


def volunteer_or_operator(
    x_volunteer_token: str | None = Header(None),
    x_operator_key: str | None = Header(None),
    x_coordinator_key: str | None = Header(None),
) -> dict:
    if is_operator(x_operator_key) or is_coordinator(x_coordinator_key):
        return {"id": None, "name": "оператор", "status": "verified"}
    return current_volunteer(x_volunteer_token)

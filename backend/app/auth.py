"""Пароли и вход по номеру телефона.

Пароль хранится только в виде хеша PBKDF2-SHA256 с солью — сам пароль сервер не знает.
После 5 неудачных попыток вход по этому номеру закрывается на 10 минут.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
import time

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator

from . import db
from .schemas import _phone

ITERATIONS = 200_000
MAX_FAILS, LOCK_SECONDS = 5, 600


def hash_pw(password: str) -> str:
    salt = secrets.token_bytes(16)
    h = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
    return f"pbkdf2${ITERATIONS}${salt.hex()}${h.hex()}"


def check_pw(password: str, stored: str | None) -> bool:
    if not stored:
        return False
    try:
        _, it, salt, h = stored.split("$")
        got = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(it))
    except ValueError:
        return False
    return hmac.compare_digest(got.hex(), h)


_fails: dict[str, list[float]] = {}
_lock = threading.Lock()


def _locked(phone: str) -> bool:
    now = time.time()
    with _lock:
        recent = [t for t in _fails.get(phone, []) if now - t < LOCK_SECONDS]
        _fails[phone] = recent
        return len(recent) >= MAX_FAILS


def _fail(phone: str) -> None:
    with _lock:
        _fails.setdefault(phone, []).append(time.time())


def reset_fails() -> None:
    with _lock:
        _fails.clear()


class LoginIn(BaseModel):
    phone: str
    password: str = Field(min_length=1, max_length=100)

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        return _phone(v)


class PasswordIn(BaseModel):
    password: str = Field(max_length=100)

    @field_validator("password")
    @classmethod
    def check_password(cls, v: str) -> str:
        if len(v) < 6:
            raise ValueError("Пароль — минимум 6 символов.")
        return v


router = APIRouter(tags=["вход"])


@router.post("/api/login")
def login(body: LoginIn):
    """Вход по телефону и паролю. Сначала ищем волонтёра, потом нуждающегося.

    Ответ: {"role": "volunteer", "token", "volunteer"} или {"role": "recipient", "token", "recipient"}."""
    if _locked(body.phone):
        raise HTTPException(429, "Слишком много попыток. Попробуйте через 10 минут.")
    with db.tx() as conn:
        for r in conn.execute("SELECT * FROM volunteers WHERE phone=? ORDER BY id DESC", (body.phone,)):
            if check_pw(body.password, r["pw"]):
                return {"role": "volunteer", "token": r["token"], "volunteer": db.row_to_volunteer(r)}
        for r in conn.execute("SELECT * FROM recipients WHERE phone=? ORDER BY id DESC", (body.phone,)):
            if check_pw(body.password, r["pw"]):
                return {"role": "recipient", "token": r["token"], "recipient": db.row_to_recipient(r)}
    _fail(body.phone)
    raise HTTPException(401, "Неверный телефон или пароль.")

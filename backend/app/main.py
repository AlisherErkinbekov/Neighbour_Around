"""Сервер «Звонки волонтёрам»: API + раздача сайта (папка frontend).

Запуск локально (из папки backend):
    uvicorn app.main:app --reload
Документация API откроется на http://127.0.0.1:8000/api/docs
"""

from __future__ import annotations

import json
import os
import secrets
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import db
from .phone import ERROR_TEXT, validate_kg_phone
from .schemas import CallIn, CallPatch, PhoneCheck, VolunteerIn
from .seed import seed_if_empty

VERSION = "1.0.0"
FRONTEND = Path(os.environ.get("FRONTEND_DIR", Path(__file__).resolve().parents[2] / "frontend"))
OPERATOR_KEY = os.environ.get("OPERATOR_KEY")  # ключ для телефонии/операторов (необязательно)


def now_ms() -> int:
    return int(time.time() * 1000)


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init_db()
    if os.environ.get("SEED_DEMO", "1") != "0":
        seed_if_empty()
    yield


app = FastAPI(
    title="Звонки волонтёрам — API",
    version=VERSION,
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
    lifespan=lifespan,
)

# Если сайт размещён отдельно от API (другой домен), перечислите его в CORS_ORIGINS через запятую.
origins = [o.strip() for o in os.environ.get("CORS_ORIGINS", "").split(",") if o.strip()]
if origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError):
    """Понятные ошибки вместо технического списка: {"error": "...", "field": "phone"}."""
    first = exc.errors()[0] if exc.errors() else {}
    msg = str(first.get("msg", "Проверьте данные."))
    msg = msg.removeprefix("Value error, ")
    loc = [str(x) for x in first.get("loc", []) if x not in ("body",)]
    return JSONResponse(
        status_code=422,
        content={"error": msg, "field": loc[0] if loc else None, "details": jsonable(exc.errors())},
    )


def jsonable(errors: list) -> list:
    return [{k: v for k, v in e.items() if k in ("loc", "msg", "type")} for e in errors]


# ---------- авторизация волонтёра ----------
# При регистрации сервер выдаёт секретный токен; браузер хранит его и
# присылает в заголовке X-Volunteer-Token. Пароли и SMS — следующий шаг.


def current_volunteer(x_volunteer_token: str | None = Header(None)) -> dict:
    if not x_volunteer_token:
        raise HTTPException(401, "Нужно зарегистрироваться как волонтёр.")
    with db.tx() as conn:
        r = conn.execute("SELECT * FROM volunteers WHERE token = ?", (x_volunteer_token,)).fetchone()
    if not r:
        raise HTTPException(401, "Профиль не найден. Зарегистрируйтесь заново.")
    return db.row_to_volunteer(r)


def volunteer_or_operator(
    x_volunteer_token: str | None = Header(None),
    x_operator_key: str | None = Header(None),
) -> dict:
    if OPERATOR_KEY and x_operator_key and secrets.compare_digest(x_operator_key, OPERATOR_KEY):
        return {"id": None, "name": "оператор"}
    return current_volunteer(x_volunteer_token)


# ---------- служебное ----------


@app.get("/api/health", tags=["служебное"])
def health():
    return {"ok": True, "version": VERSION}


@app.post("/api/phone/check", tags=["служебное"])
def phone_check(body: PhoneCheck):
    """Проверить номер: кыргызстанский ли он и как его правильно записать."""
    r = validate_kg_phone(body.phone)
    return {
        "valid": r.valid,
        "e164": r.e164,
        "display": r.display,
        "kind": r.kind,
        "error": ERROR_TEXT.get(r.error) if r.error else None,
    }


# ---------- волонтёры ----------


def _vol_values(v: VolunteerIn) -> tuple:
    days = [d.model_dump(by_alias=True) for d in v.days]
    return (v.name, v.phone, json.dumps(v.districts), json.dumps(v.help), json.dumps(days), v.lang)


@app.post("/api/volunteers", status_code=201, tags=["волонтёры"])
def register(v: VolunteerIn):
    token = secrets.token_urlsafe(24)
    t = now_ms()
    with db.tx() as conn:
        cur = conn.execute(
            """INSERT INTO volunteers (token, name, phone, districts, help, days, lang, created_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (token, *_vol_values(v), t, t),
        )
        r = conn.execute("SELECT * FROM volunteers WHERE id = ?", (cur.lastrowid,)).fetchone()
    return {"token": token, "volunteer": db.row_to_volunteer(r)}


@app.get("/api/volunteers/me", tags=["волонтёры"])
def me(vol: dict = Depends(current_volunteer)):
    return vol


@app.put("/api/volunteers/me", tags=["волонтёры"])
def update_me(v: VolunteerIn, vol: dict = Depends(current_volunteer)):
    with db.tx() as conn:
        conn.execute(
            """UPDATE volunteers SET name=?, phone=?, districts=?, help=?, days=?, lang=?, updated_at=?
               WHERE id=?""",
            (*_vol_values(v), now_ms(), vol["id"]),
        )
        r = conn.execute("SELECT * FROM volunteers WHERE id = ?", (vol["id"],)).fetchone()
    return db.row_to_volunteer(r)


@app.delete("/api/volunteers/me", status_code=204, tags=["волонтёры"])
def delete_me(vol: dict = Depends(current_volunteer)):
    with db.tx() as conn:
        conn.execute("DELETE FROM volunteers WHERE id = ?", (vol["id"],))
    return Response(status_code=204)


# ---------- заявки (звонки) ----------


@app.get("/api/calls", tags=["заявки"])
def list_calls(
    status: str = Query("all", pattern="^(all|open|new|work|done)$"),
    district: str | None = Query(None, pattern="^(len|okt|sve|per)$"),
):
    sql, args = "SELECT * FROM calls WHERE 1=1", []
    if status == "open":
        sql += " AND status != 'done'"
    elif status != "all":
        sql += " AND status = ?"
        args.append(status)
    if district:
        sql += " AND district = ?"
        args.append(district)
    sql += " ORDER BY created_at DESC LIMIT 500"
    with db.tx() as conn:
        rows = conn.execute(sql, args).fetchall()
    return [db.row_to_call(r) for r in rows]


@app.post("/api/calls", status_code=201, tags=["заявки"])
def create_call(c: CallIn, who: dict = Depends(volunteer_or_operator)):
    """Новый звонок. Создаёт оператор линии (заголовок X-Operator-Key) или волонтёр."""
    with db.tx() as conn:
        cur = conn.execute(
            """INSERT INTO calls (created_at, name, phone, category, district, place, address, need,
               urgent, lat, lon, approx) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (now_ms(), c.name, c.phone, c.category, c.district, c.place, c.address, c.need,
             int(c.urgent), c.lat, c.lon, c.approx),
        )
        r = conn.execute("SELECT * FROM calls WHERE id = ?", (cur.lastrowid,)).fetchone()
    return db.row_to_call(r)


@app.patch("/api/calls/{call_id}", tags=["заявки"])
def update_call(call_id: int, p: CallPatch, vol: dict = Depends(current_volunteer)):
    """Взять в работу / отметить выполненной / вернуть в новые.

    Если заявку уже взял другой волонтёр — ответ 409, чтобы двое не поехали к одному человеку.
    """
    with db.tx() as conn:
        r = conn.execute("SELECT * FROM calls WHERE id = ?", (call_id,)).fetchone()
        if not r:
            raise HTTPException(404, "Заявка не найдена.")
        if p.status == "work" and r["status"] == "work" and r["volunteer_id"] not in (None, vol["id"]):
            raise HTTPException(409, f"Эту заявку уже взял волонтёр {r['volunteer'] or ''}".strip() + ".")
        if p.status == "new":
            conn.execute(
                "UPDATE calls SET status='new', volunteer=NULL, volunteer_id=NULL, done_at=NULL WHERE id=?",
                (call_id,),
            )
        elif p.status == "work":
            conn.execute(
                "UPDATE calls SET status='work', volunteer=?, volunteer_id=?, done_at=NULL WHERE id=?",
                (p.volunteer or vol["name"], vol["id"], call_id),
            )
        else:
            conn.execute(
                """UPDATE calls SET status='done', done_at=?,
                   volunteer=COALESCE(volunteer, ?), volunteer_id=COALESCE(volunteer_id, ?) WHERE id=?""",
                (now_ms(), p.volunteer or vol["name"], vol["id"], call_id),
            )
        r = conn.execute("SELECT * FROM calls WHERE id = ?", (call_id,)).fetchone()
    return db.row_to_call(r)


@app.delete("/api/calls/{call_id}", status_code=204, tags=["заявки"])
def delete_call(call_id: int, _: dict = Depends(current_volunteer)):
    """Удалить заявку (используется для «Отменить» сразу после тестового звонка)."""
    with db.tx() as conn:
        r = conn.execute("SELECT created_at FROM calls WHERE id = ?", (call_id,)).fetchone()
        if not r:
            raise HTTPException(404, "Заявка не найдена.")
        if now_ms() - r["created_at"] > 10 * 60_000:
            raise HTTPException(403, "Удалять можно только только что созданную заявку.")
        conn.execute("DELETE FROM calls WHERE id = ?", (call_id,))
    return Response(status_code=204)


# ---------- сайт ----------
# Всё, что не /api, отдаём из папки frontend: index.html, css, js, иконки.
if FRONTEND.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")

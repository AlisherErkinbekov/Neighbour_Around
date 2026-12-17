"""Сервер «Звонки волонтёрам»: API + раздача сайта (папка frontend).

Запуск локально (из папки backend):
    uvicorn app.main:app --reload
Документация API откроется на http://127.0.0.1:8000/api/docs

Разделы API:
    main.py          — служебное, волонтёры, заявки
    routes_people.py — нуждающиеся, семьи и партнёры
    routes_coord.py  — кабинет координатора
"""

from __future__ import annotations

import json
import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import auth, db, routes_coord, routes_people
from .deps import current_volunteer, now_ms, volunteer_or_operator
from .phone import ERROR_TEXT, validate_kg_phone
from .schemas import CallIn, CallPatch, PhoneCheck, PhotoIn, TrainingIn, VolunteerIn
from .seed import seed_if_empty

VERSION = "1.1.0"
FRONTEND = Path(os.environ.get("FRONTEND_DIR", Path(__file__).resolve().parents[2] / "frontend"))

HOURS_PER_CALL = 1  # сколько часов волонтёрства засчитывается за выполненную заявку
LEVELS = [(0, "novice"), (10, "helper"), (50, "mentor"), (150, "ambassador")]  # с какого часа уровень
# Правильные ответы теста (тексты вопросов — во frontend/js/i18n.js, ключ lessons)
TRAINING_KEY = [1, 2, 0, 2, 1]
TRAINING_PASS = 4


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
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["*"], allow_headers=["*"])


@app.middleware("http")
async def no_stale_files(request: Request, call_next):
    """Браузер должен перепроверять файлы сайта при каждом открытии.
    Иначе после деплоя Chrome показывает новую страницу со старыми стилями и скриптами из кэша.
    Файл не скачивается заново, если не менялся: браузер получает короткий ответ 304."""
    response = await call_next(request)
    if not request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-cache"
    else:
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError):
    """Понятные ошибки вместо технического списка: {"error": "...", "field": "phone"}."""
    first = exc.errors()[0] if exc.errors() else {}
    msg = str(first.get("msg", "Проверьте данные.")).removeprefix("Value error, ")
    loc = [str(x) for x in first.get("loc", []) if x not in ("body",)]
    details = [{k: v for k, v in e.items() if k in ("loc", "msg", "type")} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"error": msg, "field": loc[0] if loc else None, "details": details})


app.include_router(auth.router)
app.include_router(routes_people.router)
app.include_router(routes_coord.router)


# ---------- служебное ----------


@app.get("/api/health", tags=["служебное"])
def health():
    return {"ok": True, "version": VERSION}


@app.get("/api/stats", tags=["служебное"])
def stats():
    """Цифры для заглавной страницы."""
    with db.tx() as conn:
        one = lambda sql: conn.execute(sql).fetchone()[0]  # noqa: E731
        return {
            "open": one("SELECT COUNT(*) FROM calls WHERE status!='done'"),
            "done": one("SELECT COUNT(*) FROM calls WHERE status='done'"),
            "volunteers": one("SELECT COUNT(*) FROM volunteers WHERE status='verified'"),
        }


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


def level_of(hours: float) -> dict:
    cur, nxt = LEVELS[0], None
    for i, (h, name) in enumerate(LEVELS):
        if hours >= h:
            cur, nxt = (h, name), (LEVELS[i + 1] if i + 1 < len(LEVELS) else None)
    return {"level": cur[1], "level_from": cur[0], "next": nxt[1] if nxt else None, "next_at": nxt[0] if nxt else None}


def volunteer_stats(conn, vid: int) -> dict:
    done, thanks = conn.execute(
        "SELECT COUNT(*), COALESCE(SUM(thanks),0) FROM calls WHERE volunteer_id=? AND status='done'", (vid,)
    ).fetchone()
    active = conn.execute("SELECT COUNT(*) FROM calls WHERE volunteer_id=? AND status='work'", (vid,)).fetchone()[0]
    hours = done * HOURS_PER_CALL
    return {"done": done, "active": active, "thanks": thanks, "hours": hours, **level_of(hours)}


def _vol_values(v: VolunteerIn) -> tuple:
    days = [d.model_dump(by_alias=True) for d in v.days]
    return (v.name, v.phone, json.dumps(v.districts), json.dumps(v.help), json.dumps(days), v.lang, v.team)


@app.post("/api/volunteers", status_code=201, tags=["волонтёры"])
def register(v: VolunteerIn):
    if not v.password:
        raise HTTPException(422, "Придумайте пароль — минимум 6 символов. По нему вы войдёте с любого устройства.")
    token = secrets.token_urlsafe(24)
    t = now_ms()
    with db.tx() as conn:
        cur = conn.execute(
            """INSERT INTO volunteers (token, name, phone, districts, help, days, lang, team, pw, created_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (token, *_vol_values(v), auth.hash_pw(v.password), t, t),
        )
        r = conn.execute("SELECT * FROM volunteers WHERE id = ?", (cur.lastrowid,)).fetchone()
    return {"token": token, "volunteer": db.row_to_volunteer(r)}


@app.get("/api/volunteers/me", tags=["волонтёры"])
def me(vol: dict = Depends(current_volunteer)):
    """Профиль, статус проверки, часы, уровень, отзывы."""
    with db.tx() as conn:
        return {**vol, "stats": volunteer_stats(conn, vol["id"])}


@app.put("/api/volunteers/me", tags=["волонтёры"])
def update_me(v: VolunteerIn, vol: dict = Depends(current_volunteer)):
    with db.tx() as conn:
        conn.execute(
            """UPDATE volunteers SET name=?, phone=?, districts=?, help=?, days=?, lang=?, team=?, updated_at=?
               WHERE id=?""",
            (*_vol_values(v), now_ms(), vol["id"]),
        )
        if v.password:
            conn.execute("UPDATE volunteers SET pw=? WHERE id=?", (auth.hash_pw(v.password), vol["id"]))
        r = conn.execute("SELECT * FROM volunteers WHERE id = ?", (vol["id"],)).fetchone()
    return db.row_to_volunteer(r)


@app.delete("/api/volunteers/me", status_code=204, tags=["волонтёры"])
def delete_me(vol: dict = Depends(current_volunteer)):
    with db.tx() as conn:
        conn.execute("DELETE FROM volunteers WHERE id = ?", (vol["id"],))
    return Response(status_code=204)


@app.post("/api/volunteers/me/training", tags=["волонтёры"])
def training(body: TrainingIn, vol: dict = Depends(current_volunteer)):
    """Тест после обучения: 5 вопросов, нужно ответить верно хотя бы на 4."""
    correct = [a == k for a, k in zip(body.answers, TRAINING_KEY)]
    score = sum(correct)
    passed = score >= TRAINING_PASS
    status = vol["status"]
    if passed and status in ("new", "rejected"):
        status = "review" if vol["has_photo"] else "trained"
    with db.tx() as conn:
        conn.execute(
            "UPDATE volunteers SET training_score=MAX(COALESCE(training_score,0), ?), status=?, updated_at=? WHERE id=?",
            (score, status, now_ms(), vol["id"]),
        )
    return {"score": score, "passed": passed, "correct": correct, "status": status}


@app.post("/api/volunteers/me/photo", tags=["волонтёры"])
def id_photo(body: PhotoIn, vol: dict = Depends(current_volunteer)):
    """Фото документа для проверки личности. После решения координатора удаляется."""
    if vol["status"] == "verified":
        return {"status": "verified"}
    status = "review" if vol["status"] in ("trained", "review") else vol["status"]
    with db.tx() as conn:
        conn.execute("UPDATE volunteers SET id_photo=?, status=?, updated_at=? WHERE id=?",
                     (body.photo, status, now_ms(), vol["id"]))
    return {"status": status}


@app.get("/api/leaderboard", tags=["волонтёры"])
def leaderboard():
    """Рейтинг команд (вузов, школ) и волонтёров по выполненным заявкам."""
    with db.tx() as conn:
        teams = conn.execute(
            """SELECT v.team AS team, COUNT(c.id) AS done, COUNT(DISTINCT v.id) AS people
               FROM calls c JOIN volunteers v ON v.id = c.volunteer_id
               WHERE c.status='done' AND v.team IS NOT NULL
               GROUP BY v.team ORDER BY done DESC LIMIT 10"""
        ).fetchall()
        people = conn.execute(
            """SELECT v.name AS name, v.team AS team, COUNT(c.id) AS done
               FROM calls c JOIN volunteers v ON v.id = c.volunteer_id
               WHERE c.status='done' GROUP BY v.id ORDER BY done DESC LIMIT 10"""
        ).fetchall()

    def short(n: str) -> str:  # «Айпери Токтогулова» → «Айпери Т.»
        p = n.split()
        return p[0] + (f" {p[1][0]}." if len(p) > 1 else "")

    return {
        "teams": [dict(r) for r in teams],
        "people": [{"name": short(r["name"]), "team": r["team"], "done": r["done"]} for r in people],
    }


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
    """Новый звонок. Создаёт оператор линии (X-Operator-Key), координатор или волонтёр (тестовый звонок)."""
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

    Брать заявки могут только волонтёры, прошедшие обучение и проверку (status = verified).
    Если заявку уже взял другой волонтёр — ответ 409, чтобы двое не поехали к одному человеку.
    """
    with db.tx() as conn:
        r = conn.execute("SELECT * FROM calls WHERE id = ?", (call_id,)).fetchone()
        if not r:
            raise HTTPException(404, "Заявка не найдена.")
        if p.status == "work" and vol["status"] != "verified":
            raise HTTPException(403, "Сначала пройдите обучение и проверку координатором.")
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
        r = conn.execute("SELECT created_at, recipient_id FROM calls WHERE id = ?", (call_id,)).fetchone()
        if not r:
            raise HTTPException(404, "Заявка не найдена.")
        if r["recipient_id"] or now_ms() - r["created_at"] > 10 * 60_000:
            raise HTTPException(403, "Удалять можно только только что созданную тестовую заявку.")
        conn.execute("DELETE FROM calls WHERE id = ?", (call_id,))
    return Response(status_code=204)


# ---------- сайт ----------
# Всё, что не /api, отдаём из папки frontend: index.html, css, js, иконки.
if FRONTEND.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")

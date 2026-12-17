"""Нуждающиеся (регистрация, свои просьбы, «спасибо») и заявки от семей и партнёров."""

from __future__ import annotations

import secrets

from fastapi import APIRouter, Depends, Header, HTTPException, Response

from . import auth, db
from .deps import current_recipient, is_coordinator, now_ms
from .pin import validate_pin
from .schemas import LeadIn, RecipientIn, RequestIn

router = APIRouter()


@router.post("/api/recipients", status_code=201, tags=["нуждающиеся"])
def register_recipient(r: RecipientIn, x_coordinator_key: str | None = Header(None)):
    """Регистрация человека, которому нужна помощь.

    Возраст и пол сервер берёт из ПИН; полный ПИН не сохраняется (только 4 последние цифры).
    Если регистрирует координатор во время звонка (X-Coordinator-Key) — человек сразу
    считается подтверждённым звонком.
    """
    p = validate_pin(r.pin)
    by_operator = is_coordinator(x_coordinator_key)
    if not r.password and not by_operator:
        raise HTTPException(422, "Придумайте пароль — минимум 6 символов. По нему вы войдёте с любого устройства.")
    token = secrets.token_urlsafe(24)
    with db.tx() as conn:
        cur = conn.execute(
            """INSERT INTO recipients (token, name, phone, gender, birth, pin_last4, pensioner, disability,
               doc_photo, district, place, address, lat, lon, trusted_name, trusted_phone, registered_by,
               verify, status, pw, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (token, r.name, r.phone, p.gender, p.birth.isoformat(), r.pin[-4:], int(p.pensioner), r.disability,
             r.doc_photo, r.district, r.place, r.address, r.lat, r.lon, r.trusted_name, r.trusted_phone,
             "operator" if by_operator else r.registered_by,
             "call" if by_operator else "none",
             "verified" if by_operator else "pending",
             auth.hash_pw(r.password) if r.password else None, now_ms()),
        )
        row = conn.execute("SELECT * FROM recipients WHERE id=?", (cur.lastrowid,)).fetchone()
    return {"token": token, "recipient": {**db.row_to_recipient(row), "age": p.age}}


@router.get("/api/recipients/me", tags=["нуждающиеся"])
def recipient_me(rec: dict = Depends(current_recipient)):
    with db.tx() as conn:
        calls = conn.execute(
            "SELECT * FROM calls WHERE recipient_id=? ORDER BY created_at DESC LIMIT 50", (rec["id"],)
        ).fetchall()
    return {**rec, "calls": [db.row_to_call(c) for c in calls]}


@router.post("/api/recipients/me/password", status_code=204, tags=["нуждающиеся"])
def recipient_password(body: auth.PasswordIn, rec: dict = Depends(current_recipient)):
    """Задать или сменить пароль (например, если человека зарегистрировал координатор по звонку)."""
    with db.tx() as conn:
        conn.execute("UPDATE recipients SET pw=? WHERE id=?", (auth.hash_pw(body.password), rec["id"]))
    return Response(status_code=204)


@router.delete("/api/recipients/me", status_code=204, tags=["нуждающиеся"])
def recipient_delete(rec: dict = Depends(current_recipient)):
    with db.tx() as conn:
        conn.execute("DELETE FROM calls WHERE recipient_id=? AND status='new'", (rec["id"],))
        conn.execute("DELETE FROM recipients WHERE id=?", (rec["id"],))
    return Response(status_code=204)


@router.post("/api/recipients/me/calls", status_code=201, tags=["нуждающиеся"])
def recipient_request(req: RequestIn, rec: dict = Depends(current_recipient)):
    """Новая просьба. Появляется на карте волонтёров с отметкой доверия (verify)."""
    if rec["status"] == "rejected":
        raise HTTPException(403, "Координатор не подтвердил анкету. Позвоните на горячую линию.")
    with db.tx() as conn:
        open_n = conn.execute(
            "SELECT COUNT(*) FROM calls WHERE recipient_id=? AND status!='done'", (rec["id"],)
        ).fetchone()[0]
        if open_n >= 3:
            raise HTTPException(429, "У вас уже 3 открытые просьбы. Дождитесь, пока волонтёры их выполнят.")
        cur = conn.execute(
            """INSERT INTO calls (created_at, name, phone, category, district, place, address, need, urgent,
               lat, lon, approx, recipient_id, verify) VALUES (?,?,?,?,?,?,?,?,?,?,?, 'pl', ?, ?)""",
            (now_ms(), rec["name"], rec["phone"], "inv" if rec["disability"] else "pens", rec["district"],
             rec["place"], rec["address"], req.need, int(req.urgent),
             req.lat if req.lat is not None else rec["lat"], req.lon if req.lon is not None else rec["lon"],
             rec["id"], rec["verify"]),
        )
        row = conn.execute("SELECT * FROM calls WHERE id=?", (cur.lastrowid,)).fetchone()
    return db.row_to_call(row)


@router.post("/api/recipients/me/calls/{call_id}/thanks", tags=["нуждающиеся"])
def recipient_thanks(call_id: int, rec: dict = Depends(current_recipient)):
    """«Спасибо» волонтёру — засчитывается в его профиль."""
    with db.tx() as conn:
        c = conn.execute("SELECT * FROM calls WHERE id=? AND recipient_id=?", (call_id, rec["id"])).fetchone()
        if not c:
            raise HTTPException(404, "Заявка не найдена.")
        if c["status"] != "done":
            raise HTTPException(409, "Спасибо можно сказать после того, как помощь оказана.")
        conn.execute("UPDATE calls SET thanks=1 WHERE id=?", (call_id,))
        c = conn.execute("SELECT * FROM calls WHERE id=?", (call_id,)).fetchone()
    return db.row_to_call(c)


@router.post("/api/leads", status_code=201, tags=["семьи и партнёры"])
def create_lead(lead: LeadIn):
    """Заявка от родственников («Забота»), компаний или госорганов. Её видит координатор."""
    with db.tx() as conn:
        cur = conn.execute(
            "INSERT INTO leads (kind, name, contact, org, message, created_at) VALUES (?,?,?,?,?,?)",
            (lead.kind, lead.name, lead.contact, lead.org, lead.message, now_ms()),
        )
    return {"id": cur.lastrowid}

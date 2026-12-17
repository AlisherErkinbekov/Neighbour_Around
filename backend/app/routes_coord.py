"""Кабинет координатора: проверка нуждающихся и волонтёров, заявки партнёров, сводка.

Вход по паролю из переменной окружения COORDINATOR_PASSWORD.
Если она не задана, работает демо-пароль coordinator-demo — для настоящей работы обязательно задайте свой.
"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException

from . import db
from .deps import DEMO_PASSWORD, coord_password, coordinator, is_coordinator, now_ms
from .pin import age_on
from .schemas import CoordLogin, Decision

router = APIRouter(prefix="/api/coord", tags=["координатор"])


@router.post("/login")
def login(body: CoordLogin):
    if not is_coordinator(body.password):
        raise HTTPException(401, "Неверный пароль координатора.")
    return {"ok": True, "demo": coord_password() == DEMO_PASSWORD}


@router.get("/queue")
def queue(_: bool = Depends(coordinator)):
    """Кого нужно проверить, заявки партнёров и сводка по городу."""
    today = date.today()
    with db.tx() as conn:
        recs = conn.execute("SELECT * FROM recipients WHERE status='pending' ORDER BY created_at").fetchall()
        vols = conn.execute(
            "SELECT * FROM volunteers WHERE status IN ('review','trained') ORDER BY status='trained', created_at"
        ).fetchall()
        leads = conn.execute("SELECT * FROM leads ORDER BY created_at DESC LIMIT 50").fetchall()
        count = lambda sql: conn.execute(sql).fetchone()[0]  # noqa: E731
        stats = {
            "calls_open": count("SELECT COUNT(*) FROM calls WHERE status!='done'"),
            "calls_done": count("SELECT COUNT(*) FROM calls WHERE status='done'"),
            "recipients": count("SELECT COUNT(*) FROM recipients WHERE status='verified'"),
            "volunteers": count("SELECT COUNT(*) FROM volunteers WHERE status='verified'"),
            "volunteers_learning": count("SELECT COUNT(*) FROM volunteers WHERE status IN ('new','trained','review')"),
            "by_district": {r[0] or "?": r[1] for r in conn.execute(
                "SELECT district, COUNT(*) FROM calls WHERE status!='done' GROUP BY district")},
        }
    out_r = []
    for r in recs:
        d = db.row_to_recipient(r, private=True)
        d["age"] = age_on(date.fromisoformat(r["birth"]), today)
        d["doc_photo"] = r["doc_photo"]
        out_r.append(d)
    out_v = []
    for v in vols:
        d = db.row_to_volunteer(v)
        d["id_photo"] = v["id_photo"]
        out_v.append(d)
    return {"recipients": out_r, "volunteers": out_v, "leads": [dict(x) for x in leads], "stats": stats}


@router.post("/recipients/{rid}")
def decide_recipient(rid: int, d: Decision, _: bool = Depends(coordinator)):
    """Подтвердить (звонком или документом) или отклонить. Фото справки после решения удаляется."""
    with db.tx() as conn:
        r = conn.execute("SELECT * FROM recipients WHERE id=?", (rid,)).fetchone()
        if not r:
            raise HTTPException(404, "Человек не найден.")
        if d.decision == "approve":
            level = "doc" if d.level == "doc" and r["doc_photo"] else "call"
            conn.execute("UPDATE recipients SET status='verified', verify=?, doc_photo=NULL WHERE id=?", (level, rid))
            conn.execute("UPDATE calls SET verify=? WHERE recipient_id=?", (level, rid))
        else:
            conn.execute("UPDATE recipients SET status='rejected', verify='none', doc_photo=NULL WHERE id=?", (rid,))
            conn.execute("DELETE FROM calls WHERE recipient_id=? AND status='new'", (rid,))
        r = conn.execute("SELECT * FROM recipients WHERE id=?", (rid,)).fetchone()
    return db.row_to_recipient(r)


@router.post("/volunteers/{vid}")
def decide_volunteer(vid: int, d: Decision, _: bool = Depends(coordinator)):
    """Допустить волонтёра к заявкам или отклонить. Фото документа после решения удаляется."""
    with db.tx() as conn:
        v = conn.execute("SELECT * FROM volunteers WHERE id=?", (vid,)).fetchone()
        if not v:
            raise HTTPException(404, "Волонтёр не найден.")
        if d.decision == "approve":
            if (v["training_score"] or 0) < 4:
                raise HTTPException(409, "Волонтёр ещё не сдал тест после обучения.")
            conn.execute("UPDATE volunteers SET status='verified', verified_at=?, id_photo=NULL WHERE id=?",
                         (now_ms(), vid))
        else:
            conn.execute("UPDATE volunteers SET status='rejected', id_photo=NULL WHERE id=?", (vid,))
        v = conn.execute("SELECT * FROM volunteers WHERE id=?", (vid,)).fetchone()
    return db.row_to_volunteer(v)

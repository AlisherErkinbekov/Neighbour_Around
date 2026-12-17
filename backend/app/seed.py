"""Демо-данные, чтобы на пустом сервере было что показать.

Все имена, номера, ПИН и адреса вымышлены. Отключить: SEED_DEMO=0.
"""

from __future__ import annotations

import json
import secrets
import time

from .auth import hash_pw
from .db import tx

MIN = 60_000
DAY = 24 * 60 * MIN

ALL_WEEK = json.dumps([{"on": True, "from": "10:00", "to": "20:00"}] * 7)

# имя, телефон, команда, районы, статус, балл теста
DEMO_PASSWORD = "demo123"
VOLUNTEERS = [
    ("Айпери Токтогулова", "+996555000111", "Университет Ала-Тоо", ["len", "sve"], "verified", 5),
    ("Тимур Асанов", "+996700000222", "КРСУ", ["okt"], "verified", 5),
    ("Нурай Бекова", "+996770000333", "Университет Ала-Тоо", ["per", "sve"], "verified", 4),
    ("Бекзат Осмонов", "+996990000444", "Школа-гимназия №5", ["len"], "review", 5),  # ждёт координатора
]

DEMO = [
    # мин назад, имя, телефон, категория, район, микрорайон, адрес, просьба, срочно, статус, волонтёр (№), доверие, lat, lon
    (4, "Галина Петровна", "+996555102231", "pens", "okt", "6-й микрорайон", "дом 14, кв. 37",
     "Закончились лекарства от давления, рецепт есть. Нужно купить и принести.", True, "new", None, "doc", 42.825054, 74.625367),
    (18, "Бакыт", "+996555410788", "inv", "len", "Джал-23 микрорайон", "дом 3, кв. 12",
     "Передвигается на коляске, нужно сопроводить в поликлинику в четверг к 10:00.", False, "new", None, "doc", 42.837862, 74.565013),
    (35, "Нина Ивановна", "+996555779002", "pens", "sve", "Учкун", "дом 58",
     "Привезти продукты на неделю, список продиктует по телефону.", False, "work", 0, "call", 42.867609, 74.703034),
    (52, "Сергей Николаевич", "+996555631540", "inv", "sve", "Микрорайон Восток-5", "дом 9, кв. 4",
     "Плохо видит, нужна помощь с оплатой коммунальных счетов.", False, "new", None, "none", 42.872614, 74.631774),
    (80, "Айгуль эже", "+996555284419", "pens", "okt", "микрорайон Асанбай", "дом 21, кв. 50",
     "Не работает лифт, 7 этаж — поднять воду и продукты.", True, "work", 1, "call", 42.818620, 74.624389),
    (110, "Мария Степановна", "+996555526011", "pens", "len", "Пишпек", "дом 40",
     "Помочь записаться к кардиологу и проводить на приём.", False, "new", None, "doc", 42.859024, 74.546897),
    (150, "Владимир", "+996555903167", "pens", "len", "Ак-Орго", "дом 6",
     "Забрать справку из соцзащиты.", False, "done", 0, "call", 42.848613, 74.521856),
]

# Выполненные заявки за прошлые дни — для часов, уровней и рейтинга: (дней назад, волонтёр №, спасибо)
HISTORY = [(1, 0, 1), (2, 0, 1), (3, 1, 1), (3, 0, 0), (4, 2, 1), (5, 1, 0), (6, 0, 1), (8, 2, 1), (9, 1, 1),
           (11, 0, 1), (12, 0, 0), (13, 2, 0)]
HISTORY_NEEDS = ["Купить продукты", "Принести лекарства", "Сопроводить к врачу", "Помочь по дому", "Поговорить по телефону"]

# Нуждающиеся, ожидающие проверки координатором
RECIPIENTS = [
    # имя, телефон, пол, дата рождения, 4 цифры ПИН, пенсионер, группа, район, микрорайон, адрес, кто регистрировал, доверенное лицо
    ("Асель Жумабаевна", "+996555771100", "f", "1958-03-12", "0045", 1, None, "sve", "Учкун", "дом 12, кв. 3",
     "relative", ("Жанара (дочь)", "+996700771100")),
    ("Эрлан Турсунович", "+996770115566", "m", "1985-06-05", "0012", 0, 2, "per", "Джал", "дом 7",
     "self", (None, None)),
]


def seed_if_empty() -> int:
    now = int(time.time() * 1000)
    with tx() as conn:
        if conn.execute("SELECT COUNT(*) FROM calls").fetchone()[0]:
            return 0
        vids = []
        for name, phone, team, dists, status, score in VOLUNTEERS:
            cur = conn.execute(
                """INSERT INTO volunteers (token, name, phone, districts, help, days, lang, team, status,
                   training_score, verified_at, created_at, updated_at) VALUES (?,?,?,?,?,?, 'ru', ?,?,?,?,?,?)""",
                (secrets.token_urlsafe(24), name, phone, json.dumps(dists), json.dumps(["food", "meds"]), ALL_WEEK,
                 team, status, score, now - 20 * DAY if status == "verified" else None, now - 30 * DAY, now),
            )
            vids.append(cur.lastrowid)
        first = lambda n: VOLUNTEERS[n][0].split()[0]  # noqa: E731
        for ago, name, phone, cat, dist, place, addr, need, urg, st, vol, verify, lat, lon in DEMO:
            conn.execute(
                """INSERT INTO calls (created_at, name, phone, category, district, place, address,
                   need, urgent, lat, lon, approx, status, volunteer, volunteer_id, done_at, verify)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?, 'pl', ?,?,?,?,?)""",
                (now - ago * MIN, name, phone, cat, dist, place, addr, need, int(urg), lat, lon,
                 st, first(vol) if vol is not None else None, vids[vol] if vol is not None else None,
                 now - 40 * MIN if st == "done" else None, verify),
            )
        for i, (days, vol, thanks) in enumerate(HISTORY):
            _, name, phone, cat, dist, place, addr, _, _, _, _, verify, lat, lon = DEMO[i % len(DEMO)]
            t = now - days * DAY
            conn.execute(
                """INSERT INTO calls (created_at, name, phone, category, district, place, address, need, urgent,
                   lat, lon, approx, status, volunteer, volunteer_id, done_at, verify, thanks)
                   VALUES (?,?,?,?,?,?,?,?,0,?,?, 'pl', 'done', ?,?,?,?,?)""",
                (t, name, phone, cat, dist, place, addr, HISTORY_NEEDS[i % len(HISTORY_NEEDS)], lat, lon,
                 first(vol), vids[vol], t + 3 * 60 * MIN, verify, thanks),
            )
        for name, phone, g, birth, last4, pens, dis, dist, place, addr, by, (tn, tp) in RECIPIENTS:
            conn.execute(
                """INSERT INTO recipients (token, name, phone, gender, birth, pin_last4, pensioner, disability,
                   district, place, address, trusted_name, trusted_phone, registered_by, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (secrets.token_urlsafe(24), name, phone, g, birth, last4, pens, dis, dist, place, addr, tn, tp, by,
                 now - 2 * 60 * MIN),
            )
        # демо-входы: любой демо-волонтёр или нуждающийся входит с паролем demo123
        demo_pw = hash_pw(DEMO_PASSWORD)
        conn.execute("UPDATE volunteers SET pw=?", (demo_pw,))
        conn.execute("UPDATE recipients SET pw=?", (demo_pw,))
        return len(DEMO)

"""Пароли, вход по телефону и защита от подбора."""
from app.auth import check_pw, hash_pw

from .conftest import COORD, VOL, auth, register
from .test_people import REC, RT


def test_hash_is_salted_and_checkable():
    a, b = hash_pw("secret123"), hash_pw("secret123")
    assert a != b and "secret123" not in a
    assert check_pw("secret123", a) and not check_pw("secret124", a)
    assert not check_pw("x", None) and not check_pw("x", "garbage")


def test_volunteer_needs_password(client):
    r = client.post("/api/volunteers", json={**VOL, "password": None})
    assert r.status_code == 422
    r = client.post("/api/volunteers", json={**VOL, "password": "123"})
    assert r.status_code == 422 and "6" in r.json()["error"]


def test_volunteer_login_any_format(client):
    tok = register(client)["token"]
    for phone in ("0555 12-34-56", "+996555123456", "555123456"):
        r = client.post("/api/login", json={"phone": phone, "password": "secret123"})
        assert r.status_code == 200, phone
        body = r.json()
        assert body["role"] == "volunteer" and body["token"] == tok and body["volunteer"]["has_pw"]
    assert client.post("/api/login", json={"phone": VOL["phone"], "password": "wrong!!"}).status_code == 401


def test_change_password_via_profile(client):
    tok = register(client)["token"]
    assert client.put("/api/volunteers/me", json={**VOL, "password": "newpass9"}, headers=auth(tok)).status_code == 200
    assert client.post("/api/login", json={"phone": VOL["phone"], "password": "secret123"}).status_code == 401
    assert client.post("/api/login", json={"phone": VOL["phone"], "password": "newpass9"}).status_code == 200
    # без пароля в анкете старый пароль сохраняется
    client.put("/api/volunteers/me", json={**VOL, "password": None}, headers=auth(tok))
    assert client.post("/api/login", json={"phone": VOL["phone"], "password": "newpass9"}).status_code == 200


def test_recipient_login_and_set_password(client):
    assert client.post("/api/recipients", json={**REC, "password": None}).status_code == 422
    r = client.post("/api/recipients", json=REC).json()
    got = client.post("/api/login", json={"phone": REC["phone"], "password": "babushka1"}).json()
    assert got["role"] == "recipient" and got["token"] == r["token"] and "pin_last4" not in got["recipient"]
    # координатор регистрирует по звонку без пароля, человек задаёт его позже
    op = client.post("/api/recipients", json={**REC, "phone": "0700 11 22 33", "password": None}, headers=COORD).json()
    assert op["recipient"]["has_pw"] is False
    assert client.post("/api/recipients/me/password", json={"password": "123"}, headers=RT(op["token"])).status_code == 422
    assert client.post("/api/recipients/me/password", json={"password": "mypass77"}, headers=RT(op["token"])).status_code == 204
    assert client.post("/api/login", json={"phone": "0700112233", "password": "mypass77"}).json()["token"] == op["token"]


def test_lockout_after_five_fails(client):
    register(client)
    for _ in range(5):
        assert client.post("/api/login", json={"phone": VOL["phone"], "password": "nope123"}).status_code == 401
    r = client.post("/api/login", json={"phone": VOL["phone"], "password": "secret123"})
    assert r.status_code == 429


def test_password_never_returned(client):
    tok = register(client)["token"]
    me = client.get("/api/volunteers/me", headers=auth(tok)).json()
    assert "pw" not in me and "password" not in me and me["has_pw"] is True

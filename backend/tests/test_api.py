import pytest
from fastapi.testclient import TestClient

DAYS = [{"on": i < 5, "from": "18:00", "to": "21:00"} for i in range(7)]
VOL = {
    "name": "Айпери Токтогулова",
    "phone": "0555 12-34-56",
    "districts": ["len", "sve"],
    "help": ["food", "meds"],
    "days": DAYS,
    "consent": True,
}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    from app.main import app

    with TestClient(app) as c:
        yield c


def register(client, **over):
    r = client.post("/api/volunteers", json={**VOL, **over})
    assert r.status_code == 201, r.text
    return r.json()


def auth(tok):
    return {"X-Volunteer-Token": tok}


def test_health_and_site(client):
    assert client.get("/api/health").json()["ok"] is True
    page = client.get("/")
    assert page.status_code == 200
    assert "<html" in page.text


def test_demo_calls_seeded(client):
    calls = client.get("/api/calls").json()
    assert len(calls) == 7
    assert {c["district"] for c in calls} == {"len", "okt", "sve"}
    assert len(client.get("/api/calls?status=open").json()) == 6


def test_register_normalizes_phone(client):
    data = register(client)
    assert data["volunteer"]["phone"] == "+996555123456"
    me = client.get("/api/volunteers/me", headers=auth(data["token"])).json()
    assert me["name"] == "Айпери Токтогулова"
    assert me["days"][0] == {"on": True, "from": "18:00", "to": "21:00"}


@pytest.mark.parametrize(
    "over,field",
    [
        ({"phone": "+7 701 123 45 67"}, "phone"),
        ({"phone": "0555 123"}, "phone"),
        ({"phone": "0111 123 456"}, "phone"),
        ({"districts": []}, "districts"),
        ({"consent": False}, "consent"),
        ({"name": " "}, "name"),
    ],
)
def test_register_rejects(client, over, field):
    r = client.post("/api/volunteers", json={**VOL, **over})
    assert r.status_code == 422
    body = r.json()
    assert body["field"] == field
    assert body["error"]


def test_register_rejects_bad_schedule(client):
    days = [{"on": False, "from": "18:00", "to": "21:00"}] * 7
    assert client.post("/api/volunteers", json={**VOL, "days": days}).status_code == 422
    days = [{"on": True, "from": "21:00", "to": "18:00"}] + DAYS[1:]
    assert client.post("/api/volunteers", json={**VOL, "days": days}).status_code == 422


def test_update_and_delete_profile(client):
    tok = register(client)["token"]
    r = client.put("/api/volunteers/me", json={**VOL, "name": "Айпери"}, headers=auth(tok))
    assert r.json()["name"] == "Айпери"
    assert client.delete("/api/volunteers/me", headers=auth(tok)).status_code == 204
    assert client.get("/api/volunteers/me", headers=auth(tok)).status_code == 401


def test_take_call_conflict(client):
    a = register(client, name="Айпери")["token"]
    b = register(client, name="Тимур", phone="0700 111 222")["token"]
    cid = next(c["id"] for c in client.get("/api/calls?status=new").json())
    r = client.patch(f"/api/calls/{cid}", json={"status": "work"}, headers=auth(a))
    assert r.status_code == 200 and r.json()["volunteer"] == "Айпери"
    r = client.patch(f"/api/calls/{cid}", json={"status": "work"}, headers=auth(b))
    assert r.status_code == 409
    r = client.patch(f"/api/calls/{cid}", json={"status": "done"}, headers=auth(a))
    assert r.json()["status"] == "done" and r.json()["done_at"]


def test_calls_need_auth(client):
    assert client.patch("/api/calls/1", json={"status": "work"}).status_code == 401
    assert client.post("/api/calls", json={}).status_code in (401, 422)


def test_create_call_validates_phone(client):
    tok = register(client)["token"]
    call = {"name": "Тест", "phone": "0555 10-22-31", "category": "pens", "need": "Нужны продукты"}
    r = client.post("/api/calls", json=call, headers=auth(tok))
    assert r.status_code == 201 and r.json()["phone"] == "+996555102231"
    r = client.post("/api/calls", json={**call, "phone": "12345"}, headers=auth(tok))
    assert r.status_code == 422 and r.json()["field"] == "phone"
    cid = client.post("/api/calls", json=call, headers=auth(tok)).json()["id"]
    assert client.delete(f"/api/calls/{cid}", headers=auth(tok)).status_code == 204


def test_phone_check_endpoint(client):
    r = client.post("/api/phone/check", json={"phone": "0770 11 22 33"}).json()
    assert r == {"valid": True, "e164": "+996770112233", "display": "+996 770 112 233", "kind": "mobile", "error": None}
    r = client.post("/api/phone/check", json={"phone": "+7 999"}).json()
    assert r["valid"] is False and "996" in r["error"]

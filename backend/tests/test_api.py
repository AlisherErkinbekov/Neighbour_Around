import pytest

from .conftest import COORD, DAYS, PHOTO, VOL, auth, register, verified_volunteer


def test_health_and_site(client):
    assert client.get("/api/health").json()["ok"] is True
    page = client.get("/")
    assert page.status_code == 200
    assert "<html" in page.text


def test_demo_data_seeded(client):
    calls = client.get("/api/calls").json()
    assert len(calls) == 19  # 7 текущих + 12 выполненных за прошлые дни
    assert len(client.get("/api/calls?status=open").json()) == 6
    assert {c["verify"] for c in calls} == {"doc", "call", "none"}
    board = client.get("/api/leaderboard").json()
    assert board["teams"][0]["team"] == "Университет Ала-Тоо"
    assert board["people"][0]["name"] == "Айпери Т."


def test_register_normalizes_phone(client):
    data = register(client)
    assert data["volunteer"]["phone"] == "+996555123456"
    assert data["volunteer"]["status"] == "new"
    me = client.get("/api/volunteers/me", headers=auth(data["token"])).json()
    assert me["team"] == "Университет Ала-Тоо"
    assert me["days"][0] == {"on": True, "from": "18:00", "to": "21:00"}
    assert me["stats"] == {"done": 0, "active": 0, "thanks": 0, "hours": 0, "level": "novice",
                           "level_from": 0, "next": "helper", "next_at": 10}


@pytest.mark.parametrize(
    "over,field",
    [
        ({"phone": "+7 701 123 45 67"}, "phone"),
        ({"phone": "0555 123"}, "phone"),
        ({"phone": "0111 123 456"}, "phone"),
        ({"districts": []}, "districts"),
        ({"consent": False}, "consent"),
        ({"adult": False}, "adult"),
        ({"name": " "}, "name"),
    ],
)
def test_register_rejects(client, over, field):
    r = client.post("/api/volunteers", json={**VOL, **over})
    assert r.status_code == 422
    assert r.json()["field"] == field and r.json()["error"]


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


def test_training_test(client):
    tok = register(client)["token"]
    r = client.post("/api/volunteers/me/training", json={"answers": [0, 0, 0, 0, 0]}, headers=auth(tok)).json()
    assert r["passed"] is False and r["score"] == 1 and r["status"] == "new"
    r = client.post("/api/volunteers/me/training", json={"answers": [1, 2, 0, 2, 0]}, headers=auth(tok)).json()
    assert r["passed"] is True and r["score"] == 4 and r["status"] == "trained"
    assert client.post("/api/volunteers/me/photo", json={"photo": "not-a-photo"}, headers=auth(tok)).status_code == 422
    assert client.post("/api/volunteers/me/photo", json={"photo": PHOTO}, headers=auth(tok)).json()["status"] == "review"


def test_unverified_volunteer_cannot_take(client):
    tok = register(client)["token"]
    cid = client.get("/api/calls?status=new").json()[0]["id"]
    r = client.patch(f"/api/calls/{cid}", json={"status": "work"}, headers=auth(tok))
    assert r.status_code == 403


def test_take_call_conflict_and_stats(client):
    a = verified_volunteer(client, name="Айпери")
    b = verified_volunteer(client, name="Тимур", phone="0700 111 222")
    cid = client.get("/api/calls?status=new").json()[0]["id"]
    r = client.patch(f"/api/calls/{cid}", json={"status": "work"}, headers=auth(a))
    assert r.status_code == 200 and r.json()["volunteer"] == "Айпери"
    assert client.patch(f"/api/calls/{cid}", json={"status": "work"}, headers=auth(b)).status_code == 409
    r = client.patch(f"/api/calls/{cid}", json={"status": "done"}, headers=auth(a))
    assert r.json()["status"] == "done" and r.json()["done_at"]
    stats = client.get("/api/volunteers/me", headers=auth(a)).json()["stats"]
    assert stats["done"] == 1 and stats["hours"] == 1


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
    cid = client.post("/api/calls", json=call, headers=COORD).json()["id"]
    assert client.delete(f"/api/calls/{cid}", headers=auth(tok)).status_code == 204


def test_phone_check_endpoint(client):
    r = client.post("/api/phone/check", json={"phone": "0770 11 22 33"}).json()
    assert r == {"valid": True, "e164": "+996770112233", "display": "+996 770 112 233", "kind": "mobile", "error": None}
    r = client.post("/api/phone/check", json={"phone": "+7 999"}).json()
    assert r["valid"] is False and "996" in r["error"]

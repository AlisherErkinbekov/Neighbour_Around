from .conftest import COORD, PHOTO, auth, register


def test_login(client):
    assert client.post("/api/coord/login", json={"password": "wrong"}).status_code == 401
    assert client.post("/api/coord/login", json={"password": "test-coord"}).json() == {"ok": True, "demo": False}
    assert client.get("/api/coord/queue").status_code == 401


def test_queue_has_demo_people(client):
    q = client.get("/api/coord/queue", headers=COORD).json()
    assert [r["name"] for r in q["recipients"]] == ["Асель Жумабаевна", "Эрлан Турсунович"]
    assert q["recipients"][0]["age"] >= 68 and q["recipients"][0]["pin_last4"] == "0045"
    assert [v["name"] for v in q["volunteers"]] == ["Бекзат Осмонов"]
    assert q["stats"]["volunteers"] == 3 and q["stats"]["calls_open"] == 6


def test_volunteer_needs_test_before_approval(client):
    data = register(client)
    vid, tok = data["volunteer"]["id"], data["token"]
    assert client.post(f"/api/coord/volunteers/{vid}", json={"decision": "approve"}, headers=COORD).status_code == 409
    client.post("/api/volunteers/me/training", json={"answers": [1, 2, 0, 2, 1]}, headers=auth(tok))
    client.post("/api/volunteers/me/photo", json={"photo": PHOTO}, headers=auth(tok))
    q = client.get("/api/coord/queue", headers=COORD).json()
    mine = next(v for v in q["volunteers"] if v["id"] == vid)
    assert mine["id_photo"] == PHOTO and mine["status"] == "review"
    v = client.post(f"/api/coord/volunteers/{vid}", json={"decision": "approve"}, headers=COORD).json()
    assert v["status"] == "verified" and v["has_photo"] is False  # фото удалено после проверки


def test_doc_level_needs_photo(client):
    rid = client.get("/api/coord/queue", headers=COORD).json()["recipients"][1]["id"]  # без фото
    r = client.post(f"/api/coord/recipients/{rid}", json={"decision": "approve", "level": "doc"}, headers=COORD)
    assert r.json()["verify"] == "call"


def test_leads_visible(client):
    client.post("/api/leads", json={"kind": "company", "name": "Айбек", "contact": "0555 123 456",
                                    "org": "ОсОО Пример", "consent": True})
    q = client.get("/api/coord/queue", headers=COORD).json()
    assert q["leads"][0]["org"] == "ОсОО Пример"

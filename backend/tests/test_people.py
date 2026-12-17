import pytest

from .conftest import COORD, PHOTO, auth, verified_volunteer

REC = {
    "name": "Галина Петровна",
    "phone": "0555 10 22 31",
    "pin": "11203195800045",  # женщина, 12.03.1958 — пенсионер
    "district": "okt",
    "place": "6-й микрорайон",
    "address": "дом 14, кв. 37",
    "lat": 42.825,
    "lon": 74.625,
    "password": "babushka1",
    "consent": True,
}
RT = lambda tok: {"X-Recipient-Token": tok}  # noqa: E731


def reg(client, **over):
    r = client.post("/api/recipients", json={**REC, **over})
    assert r.status_code == 201, r.text
    return r.json()


def test_register_pensioner_by_pin(client):
    data = reg(client)
    rec = data["recipient"]
    assert rec["gender"] == "f" and rec["birth"] == "1958-03-12" and rec["pensioner"] is True
    assert rec["status"] == "pending" and rec["verify"] == "none"
    assert rec["phone"] == "+996555102231"
    assert "pin" not in rec and "pin_last4" not in rec  # ПИН наружу не отдаём


def test_young_without_disability_rejected(client):
    r = client.post("/api/recipients", json={**REC, "pin": "20506198500012"})
    assert r.status_code == 422 and "инвалидност" in r.json()["error"]
    data = reg(client, pin="20506198500012", disability=2, doc_photo=PHOTO)
    assert data["recipient"]["disability"] == 2 and data["recipient"]["has_photo"] is True


@pytest.mark.parametrize("over,field", [({"pin": "123"}, "pin"), ({"pin": "31503195500123"}, "pin"),
                                        ({"phone": "+7 701 1234567"}, "phone"), ({"doc_photo": "x"}, "doc_photo")])
def test_register_validation(client, over, field):
    r = client.post("/api/recipients", json={**REC, **over})
    assert r.status_code == 422 and r.json()["field"] == field


def test_relative_needs_trusted_contact(client):
    assert client.post("/api/recipients", json={**REC, "registered_by": "relative"}).status_code == 422
    reg(client, registered_by="relative", trusted_name="Жанара", trusted_phone="0700 77 11 00")


def test_operator_registration_is_verified(client):
    rec = client.post("/api/recipients", json=REC, headers=COORD).json()["recipient"]
    assert rec["status"] == "verified" and rec["verify"] == "call" and rec["registered_by"] == "operator"


def test_request_flow_with_thanks(client):
    tok = reg(client, disability=1, doc_photo=PHOTO)["token"]
    call = client.post("/api/recipients/me/calls", json={"need": "Купить лекарства", "urgent": True}, headers=RT(tok))
    assert call.status_code == 201
    call = call.json()
    assert call["category"] == "inv" and call["verify"] == "none" and call["district"] == "okt"
    # координатор подтверждает документом → отметка доверия у заявки меняется
    rid = client.get("/api/recipients/me", headers=RT(tok)).json()["id"]
    client.post(f"/api/coord/recipients/{rid}", json={"decision": "approve", "level": "doc"}, headers=COORD)
    me = client.get("/api/recipients/me", headers=RT(tok)).json()
    assert me["verify"] == "doc" and me["has_photo"] is False and me["calls"][0]["verify"] == "doc"
    # волонтёр выполняет, человек говорит спасибо
    vt = verified_volunteer(client)
    assert client.post(f"/api/recipients/me/calls/{call['id']}/thanks", headers=RT(tok)).status_code == 409
    client.patch(f"/api/calls/{call['id']}", json={"status": "work"}, headers=auth(vt))
    client.patch(f"/api/calls/{call['id']}", json={"status": "done"}, headers=auth(vt))
    assert client.post(f"/api/recipients/me/calls/{call['id']}/thanks", headers=RT(tok)).json()["thanks"] is True
    assert client.get("/api/volunteers/me", headers=auth(vt)).json()["stats"]["thanks"] == 1


def test_open_requests_limit(client):
    tok = reg(client)["token"]
    for _ in range(3):
        assert client.post("/api/recipients/me/calls", json={"need": "Продукты"}, headers=RT(tok)).status_code == 201
    assert client.post("/api/recipients/me/calls", json={"need": "Продукты"}, headers=RT(tok)).status_code == 429


def test_rejected_cannot_request(client):
    data = reg(client)
    client.post(f"/api/coord/recipients/{data['recipient']['id']}", json={"decision": "reject"}, headers=COORD)
    r = client.post("/api/recipients/me/calls", json={"need": "Продукты"}, headers=RT(data["token"]))
    assert r.status_code == 403


def test_recipient_delete(client):
    tok = reg(client)["token"]
    assert client.delete("/api/recipients/me", headers=RT(tok)).status_code == 204
    assert client.get("/api/recipients/me", headers=RT(tok)).status_code == 401


@pytest.mark.parametrize("contact,ok", [("+7 916 123 45 67", True), ("0555 123 456", True),
                                        ("son@example.com", True), ("12345", False)])
def test_leads(client, contact, ok):
    lead = {"kind": "family", "name": "Азамат", "contact": contact, "org": "Москва",
            "message": "Нужна помощь маме в Бишкеке", "consent": True}
    r = client.post("/api/leads", json=lead)
    assert (r.status_code == 201) is ok

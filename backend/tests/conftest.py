import pytest
from fastapi.testclient import TestClient

DAYS = [{"on": i < 5, "from": "18:00", "to": "21:00"} for i in range(7)]
VOL = {
    "name": "Айпери Токтогулова",
    "phone": "0555 12-34-56",
    "districts": ["len", "sve"],
    "help": ["food", "meds"],
    "days": DAYS,
    "team": "Университет Ала-Тоо",
    "password": "secret123",
    "consent": True,
}
COORD = {"X-Coordinator-Key": "test-coord"}
PHOTO = "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQ=="


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("COORDINATOR_PASSWORD", "test-coord")
    from app.auth import reset_fails
    from app.main import app

    reset_fails()
    with TestClient(app) as c:
        yield c


def auth(tok):
    return {"X-Volunteer-Token": tok}


def register(client, **over):
    r = client.post("/api/volunteers", json={**VOL, **over})
    assert r.status_code == 201, r.text
    return r.json()


def verified_volunteer(client, **over):
    """Волонтёр, прошедший весь путь: анкета → тест → фото → проверка координатором."""
    data = register(client, **over)
    tok = data["token"]
    assert client.post("/api/volunteers/me/training", json={"answers": [1, 2, 0, 2, 1]}, headers=auth(tok)).json()["passed"]
    assert client.post("/api/volunteers/me/photo", json={"photo": PHOTO}, headers=auth(tok)).json()["status"] == "review"
    r = client.post(f"/api/coord/volunteers/{data['volunteer']['id']}", json={"decision": "approve"}, headers=COORD)
    assert r.json()["status"] == "verified"
    return tok

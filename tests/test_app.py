import os
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health():
    old = os.environ.pop("NOVA_ACCESS_PASSWORD", None)
    try:
        response = client.get("/api/health")
        assert response.status_code == 200
        assert response.json()["status"] == "ok"
    finally:
        if old is not None:
            os.environ["NOVA_ACCESS_PASSWORD"] = old


def test_all_four_slots_are_reported(monkeypatch):
    monkeypatch.delenv("NOVA_ACCESS_PASSWORD", raising=False)
    response = client.get("/api/models")
    assert response.status_code == 200
    data = response.json()
    assert len(data["models"]) == 3
    assert data["image_model"]["id"] == "nova-image-1-lite-1b"
    assert all(not model["is_nova_checkpoint"] for model in data["models"])


def test_access_password(monkeypatch):
    monkeypatch.setenv("NOVA_ACCESS_PASSWORD", "test-code")
    assert client.get("/api/models").status_code == 401
    assert client.get("/api/models", headers={"X-NOVA-Access": "test-code"}).status_code == 200


def test_homepage():
    response = client.get("/")
    assert response.status_code == 200
    assert "NOVA AI" in response.text
    assert "Image Studio" in response.text

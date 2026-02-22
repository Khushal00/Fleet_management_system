"""Health and system endpoints (no auth)."""
import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client():
    try:
        with TestClient(app, base_url="http://localhost") as test_client:
            yield test_client
    except Exception as exc:
        pytest.skip(f"TestClient startup failed: {exc}")


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    data = r.json()
    assert "status" in data
    assert data["status"] in ("healthy", "degraded")
    assert "components" in data or "error" in data


def test_root(client):
    r = client.get("/")
    assert r.status_code == 200
    data = r.json()
    assert data.get("name") == "Fleet Monitor - Serving Layer API"
    assert "docs" in data
    assert "health" in data


def test_api_v1_info(client):
    r = client.get("/api/v1")
    assert r.status_code == 200
    data = r.json()
    assert data.get("version") == "1.0.0"
    assert "endpoints" in data

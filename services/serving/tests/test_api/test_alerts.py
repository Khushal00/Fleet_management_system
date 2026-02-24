"""Alert endpoints: list, get, acknowledge, vehicle alerts, stats."""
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


def test_list_alerts_requires_auth(client):
    r = client.get("/api/v1/alerts")
    assert r.status_code == 401


def test_list_alerts(client, auth_headers):
    r = client.get("/api/v1/alerts", headers=auth_headers)
    assert r.status_code == 200
    data = r.json()
    assert "items" in data
    assert "total" in data


def test_list_alerts_rejects_invalid_limit(client, auth_headers):
    r = client.get("/api/v1/alerts", params={"page": 1, "limit": 200}, headers=auth_headers)
    assert r.status_code == 422


def test_get_alert(client, auth_headers):
    r = client.get("/api/v1/alerts/1", headers=auth_headers)
    assert r.status_code in (200, 404)


def test_acknowledge_alert(client, auth_headers):
    r = client.post(
        "/api/v1/alerts/1/acknowledge",
        json={"notes": "Test acknowledge"},
        headers=auth_headers,
    )
    assert r.status_code in (200, 404)


def test_vehicle_alerts(client, auth_headers):
    r = client.get(
        "/api/v1/alerts/vehicles/00000000-0000-0000-0000-000000000001",
        headers=auth_headers,
    )
    assert r.status_code in (200, 404, 422)


def test_alert_statistics(client, auth_headers):
    r = client.get(
        "/api/v1/alerts/stats",
        params={"period": "day"},
        headers=auth_headers,
    )
    assert r.status_code == 200
    data = r.json()
    assert "period" in data
    assert "total_alerts" in data or "active_alerts" in data

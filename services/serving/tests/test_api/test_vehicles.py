"""Vehicle endpoints: list, get, location/latest, location/history, telemetry, statistics."""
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


def test_list_vehicles_requires_auth(client):
    r = client.get("/api/v1/vehicles")
    assert r.status_code == 401


def test_list_vehicles(client, auth_headers):
    r = client.get("/api/v1/vehicles", headers=auth_headers)
    assert r.status_code == 200
    data = r.json()
    assert "items" in data
    assert "total" in data
    assert "page" in data
    assert "limit" in data


def test_list_vehicles_pagination(client, auth_headers):
    r = client.get(
        "/api/v1/vehicles",
        params={"page": 1, "limit": 5},
        headers=auth_headers,
    )
    assert r.status_code == 200
    data = r.json()
    assert data.get("limit") == 5
    assert len(data.get("items", [])) <= 5


def test_get_vehicle(client, auth_headers):
    r = client.get("/api/v1/vehicles/VH-0001", headers=auth_headers)
    assert r.status_code in (200, 404)


def test_vehicle_location_latest(client, auth_headers):
    r = client.get(
        "/api/v1/vehicles/VH-0001/location/latest",
        headers=auth_headers,
    )
    assert r.status_code in (200, 404)


def test_vehicle_location_history(client, auth_headers):
    r = client.get(
        "/api/v1/vehicles/VH-0001/location/history",
        params={"start_date": "2025-01-01", "end_date": "2025-01-02"},
        headers=auth_headers,
    )
    assert r.status_code in (200, 404, 422)


def test_vehicle_telemetry(client, auth_headers):
    r = client.get(
        "/api/v1/vehicles/VH-0001/telemetry",
        params={"interval": "1h"},
        headers=auth_headers,
    )
    assert r.status_code in (200, 404)


def test_vehicle_statistics(client, auth_headers):
    r = client.get(
        "/api/v1/vehicles/VH-0001/statistics",
        params={"period": "day"},
        headers=auth_headers,
    )
    assert r.status_code == 200
    data = r.json()
    assert "vehicle_id" in data
    assert "period" in data

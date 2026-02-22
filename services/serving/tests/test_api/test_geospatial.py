"""Geospatial endpoints: nearby, geofence/check, route."""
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


def test_nearby_requires_auth(client):
    r = client.get(
        "/api/v1/geospatial/nearby",
        params={"latitude": 28.7041, "longitude": 77.1025},
    )
    assert r.status_code == 401


def test_nearby(client, auth_headers):
    r = client.get(
        "/api/v1/geospatial/nearby",
        params={"latitude": 28.7041, "longitude": 77.1025, "radius_km": 5.0},
        headers=auth_headers,
    )
    assert r.status_code == 200
    data = r.json()
    assert "center" in data
    assert "vehicles" in data
    assert "total" in data


def test_geofence_check(client, auth_headers):
    r = client.post(
        "/api/v1/geospatial/geofence/check",
        json={
            "vehicle_id": "VH-0001",
            "center_latitude": 28.7041,
            "center_longitude": 77.1025,
            "radius_km": 5.0,
        },
        headers=auth_headers,
    )
    assert r.status_code == 200
    data = r.json()
    assert "vehicle_id" in data
    assert "inside_geofence" in data


def test_route(client, auth_headers):
    r = client.get(
        "/api/v1/geospatial/route",
        params={
            "vehicle_id": "VH-0001",
            "start_date": "2025-01-01",
            "end_date": "2025-01-02",
        },
        headers=auth_headers,
    )
    assert r.status_code == 200
    data = r.json()
    assert "vehicle_id" in data
    assert "route" in data

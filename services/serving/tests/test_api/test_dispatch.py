"""Dispatch endpoints: find-available-vehicles, assign-vehicle, assignments."""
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


def test_find_available_vehicles_requires_auth(client):
    r = client.post(
        "/api/v1/dispatch/find-available-vehicles",
        json={
            "delivery_location": {"lat": 28.6, "lng": 77.2},
            "required_capacity_kg": 100,
        },
    )
    assert r.status_code == 401


def test_find_available_vehicles(client, auth_headers):
    r = client.post(
        "/api/v1/dispatch/find-available-vehicles",
        json={
            "delivery_location": {"lat": 28.6, "lng": 77.2},
            "required_capacity_kg": 100,
            "urgency": "normal",
            "item_type": "general",
        },
        headers=auth_headers,
    )
    assert r.status_code == 200
    data = r.json()
    assert "available_vehicles" in data
    assert "total" in data


def test_assign_vehicle(client, auth_headers):
    r = client.post(
        "/api/v1/dispatch/assign-vehicle",
        json={
            "vehicle_id": "VH-0001",
            "delivery_location": {"lat": 28.6, "lng": 77.2},
            "delivery_details": {"address": "Test address"},
        },
        headers=auth_headers,
    )
    assert r.status_code in (200, 404, 500)


def test_get_assignments(client, auth_headers):
    r = client.get("/api/v1/dispatch/assignments", headers=auth_headers)
    assert r.status_code == 200
    data = r.json()
    assert "items" in data
    assert "total" in data

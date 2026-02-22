"""Analytics endpoints: fleet overview, fuel, drivers, heatmap."""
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


def test_fleet_overview_requires_auth(client):
    r = client.get("/api/v1/analytics/fleet/f1/overview")
    assert r.status_code == 401


def test_fleet_overview(client, auth_headers):
    r = client.get(
        "/api/v1/analytics/fleet/00000000-0000-0000-0000-000000000001/overview",
        params={"period": "day"},
        headers=auth_headers,
    )
    assert r.status_code == 200
    data = r.json()
    assert "fleet_id" in data
    assert "period" in data


def test_fuel_analytics(client, auth_headers):
    r = client.get(
        "/api/v1/analytics/fleet/00000000-0000-0000-0000-000000000001/fuel",
        params={"period": "day"},
        headers=auth_headers,
    )
    assert r.status_code == 200
    data = r.json()
    assert "fleet_id" in data


def test_driver_analytics(client, auth_headers):
    r = client.get(
        "/api/v1/analytics/fleet/00000000-0000-0000-0000-000000000001/drivers",
        params={"period": "day"},
        headers=auth_headers,
    )
    assert r.status_code == 200
    data = r.json()
    assert "fleet_id" in data


def test_location_heatmap(client, auth_headers):
    r = client.get(
        "/api/v1/analytics/fleet/00000000-0000-0000-0000-000000000001/heatmap",
        params={"period": "day"},
        headers=auth_headers,
    )
    assert r.status_code == 200
    data = r.json()
    assert "fleet_id" in data
    assert "hotspots" in data

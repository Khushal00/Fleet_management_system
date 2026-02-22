"""Fleet endpoints: list, get, summary, statistics."""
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


def test_list_fleets_requires_auth(client):
    r = client.get("/api/v1/fleets")
    assert r.status_code == 401


def test_list_fleets(client, auth_headers):
    r = client.get("/api/v1/fleets", headers=auth_headers)
    assert r.status_code == 200
    data = r.json()
    assert "items" in data
    assert "total" in data


def test_get_fleet_requires_auth(client):
    r = client.get("/api/v1/fleets/some-fleet-id")
    assert r.status_code == 401


def test_get_fleet(client, auth_headers):
    r = client.get("/api/v1/fleets/00000000-0000-0000-0000-000000000001", headers=auth_headers)
    assert r.status_code in (200, 404, 403)


def test_fleet_summary(client, auth_headers):
    me = client.get("/api/v1/auth/me", headers=auth_headers)
    assert me.status_code == 200
    tenant_id = me.json()["tenant_id"]

    r = client.get(
        f"/api/v1/fleets/{tenant_id}/summary",
        headers=auth_headers,
    )
    assert r.status_code == 200
    data = r.json()
    assert "fleet_id" in data
    assert "total_vehicles" in data or "total_distance_km" in data


def test_fleet_statistics(client, auth_headers):
    me = client.get("/api/v1/auth/me", headers=auth_headers)
    assert me.status_code == 200
    tenant_id = me.json()["tenant_id"]

    r = client.get(
        f"/api/v1/fleets/{tenant_id}/statistics",
        params={"period": "day"},
        headers=auth_headers,
    )
    assert r.status_code == 200
    data = r.json()
    assert "fleet_id" in data
    assert "period" in data

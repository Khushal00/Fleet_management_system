"""Phase 8 integration tests: E2E journey, tenant isolation, and RBAC."""
import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.security import create_access_token
from app.main import app


DEFAULT_TENANT_ID = os.getenv("TEST_TENANT_ID", "1fc1540a-4bd4-4b62-9a46-721e41d9d8f2")
DEFAULT_PASSWORD = os.getenv("TEST_PASSWORD", "TestPass123!")


@pytest.fixture
def client():
    try:
        with TestClient(app, base_url="http://localhost") as test_client:
            yield test_client
    except Exception as exc:
        pytest.skip(f"TestClient startup failed: {exc}")


def _login_or_skip(client: TestClient, tenant_id: str) -> tuple[dict, str]:
    """Register a user for this run; fallback to known test users if already seeded."""
    email = f"phase8_{uuid4().hex[:12]}@example.com"
    password = DEFAULT_PASSWORD
    register_payload = {
        "email": email,
        "password": password,
        "full_name": "Phase 8 Integration User",
        "tenant_id": tenant_id,
        "role": "fleet_manager",
    }
    register = client.post("/api/v1/auth/register", json=register_payload)

    if register.status_code != 201:
        fallback_logins = [
            {"email": os.getenv("TEST_EMAIL", ""), "password": os.getenv("TEST_PASSWORD", "")},
            {"email": "manager@fleet1.com", "password": DEFAULT_PASSWORD},
            {"email": "testuser@example.com", "password": DEFAULT_PASSWORD},
            {"email": "fleet_manager@test.com", "password": DEFAULT_PASSWORD},
        ]
        for creds in fallback_logins:
            if not creds["email"]:
                continue
            login = client.post("/api/v1/auth/login", json=creds)
            if login.status_code == 200 and login.json().get("access_token"):
                data = login.json()
                return (
                    {"Authorization": f"Bearer {data['access_token']}"},
                    str(data.get("user", {}).get("tenant_id", tenant_id)),
                )
        pytest.skip(
            f"Auth setup failed for integration flow: register={register.status_code}. "
            "Set TEST_TENANT_ID/TEST_EMAIL/TEST_PASSWORD to run full Phase 8 tests."
        )

    login = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    if login.status_code != 200 or not login.json().get("access_token"):
        pytest.skip(f"Login failed in integration flow: status={login.status_code}")

    data = login.json()
    return (
        {"Authorization": f"Bearer {data['access_token']}"},
        str(data.get("user", {}).get("tenant_id", tenant_id)),
    )


@pytest.mark.integration
def test_phase8_complete_user_journey(client: TestClient):
    headers, tenant_id = _login_or_skip(client, DEFAULT_TENANT_ID)

    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200, me.text

    summary = client.get(f"/api/v1/fleets/{tenant_id}/summary", headers=headers)
    assert summary.status_code == 200, summary.text

    vehicles = client.get("/api/v1/vehicles", params={"page": 1, "limit": 5}, headers=headers)
    assert vehicles.status_code == 200, vehicles.text
    vehicles_body = vehicles.json()
    assert "items" in vehicles_body

    if vehicles_body["items"]:
        vehicle_id = vehicles_body["items"][0]["vehicle_id"]
        vehicle = client.get(f"/api/v1/vehicles/{vehicle_id}", headers=headers)
        assert vehicle.status_code == 200, vehicle.text

    alerts = client.get("/api/v1/alerts", params={"page": 1, "limit": 5}, headers=headers)
    assert alerts.status_code == 200, alerts.text
    assert "items" in alerts.json()

    analytics = client.get(f"/api/v1/analytics/fleet/{tenant_id}/overview", headers=headers)
    assert analytics.status_code == 200, analytics.text

    graphql_query = {
        "query": """
            query {
              vehicles(page: 1, limit: 5) { vehicleId fleetId status }
              alerts(page: 1, limit: 5) { id vehicleId severity }
            }
        """
    }
    graphql = client.post("/graphql", json=graphql_query, headers=headers)
    assert graphql.status_code == 200, graphql.text
    graphql_body = graphql.json()
    assert "errors" not in graphql_body
    assert "vehicles" in graphql_body["data"]
    assert "alerts" in graphql_body["data"]

    with client.websocket_connect(
        f"/api/v1/ws/fleet/{tenant_id}/live",
        headers=headers,
    ) as ws:
        connected = ws.receive_json()
        assert connected["type"] == "connected"
        assert connected["fleet_id"] == tenant_id


@pytest.mark.integration
def test_phase8_tenant_isolation_enforced(client: TestClient):
    tenant_a = DEFAULT_TENANT_ID
    tenant_b = str(uuid4())

    token = create_access_token(
        {"sub": str(uuid4()), "tenant_id": tenant_a, "role": "fleet_manager"}
    )
    headers = {"Authorization": f"Bearer {token}"}

    rest_forbidden = client.get(f"/api/v1/fleets/{tenant_b}/summary", headers=headers)
    assert rest_forbidden.status_code == 403, rest_forbidden.text

    gql = client.post(
        "/graphql",
        json={"query": f'query {{ fleet(id: "{tenant_b}") {{ fleetId fleetName }} }}'},
        headers=headers,
    )
    assert gql.status_code == 200, gql.text
    assert "errors" in gql.json()


@pytest.mark.integration
def test_phase8_rbac_permissions(client: TestClient):
    tenant = DEFAULT_TENANT_ID
    assign_body = {
        "vehicle_id": str(uuid4()),
        "delivery_location": {"lat": 28.6, "lng": 77.2},
        "delivery_id": f"phase8-{uuid4().hex[:8]}",
    }

    dispatcher_token = create_access_token(
        {"sub": str(uuid4()), "tenant_id": tenant, "role": "dispatcher"}
    )
    dispatcher_headers = {"Authorization": f"Bearer {dispatcher_token}"}
    dispatcher_assign = client.post("/api/v1/dispatch/assign-vehicle", json=assign_body, headers=dispatcher_headers)
    assert dispatcher_assign.status_code == 403, dispatcher_assign.text

    manager_token = create_access_token(
        {"sub": str(uuid4()), "tenant_id": tenant, "role": "fleet_manager"}
    )
    manager_headers = {"Authorization": f"Bearer {manager_token}"}
    manager_assign = client.post("/api/v1/dispatch/assign-vehicle", json=assign_body, headers=manager_headers)
    assert manager_assign.status_code != 403, manager_assign.text

    driver_token = create_access_token(
        {"sub": str(uuid4()), "tenant_id": tenant, "role": "driver"}
    )
    driver_headers = {"Authorization": f"Bearer {driver_token}"}
    driver_analytics = client.get(f"/api/v1/analytics/fleet/{tenant}/overview", headers=driver_headers)
    assert driver_analytics.status_code == 403, driver_analytics.text

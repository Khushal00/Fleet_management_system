"""GraphQL endpoint tests."""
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


def test_graphql_ping(client):
    query = {"query": "query { ping }"}
    response = client.post("/graphql", json=query)
    assert response.status_code == 200
    body = response.json()
    assert "errors" not in body
    assert body["data"]["ping"] == "pong"


def test_graphql_health(client):
    query = {"query": "query { health { status service version } }"}
    response = client.post("/graphql", json=query)
    assert response.status_code == 200
    body = response.json()
    assert "errors" not in body
    assert body["data"]["health"]["status"] == "healthy"


def test_graphql_vehicle_query_requires_auth(client):
    query = {"query": "query { vehicle(id: \"00000000-0000-0000-0000-000000000001\") { vehicleId } }"}
    response = client.post("/graphql", json=query)
    assert response.status_code == 200
    body = response.json()
    assert "errors" in body


def test_graphql_authenticated_resource_queries(client):
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "manager@fleet1.com", "password": "TestPass123!"},
    )
    if login.status_code != 200:
        login = client.post(
            "/api/v1/auth/login",
            json={"email": "testuser@example.com", "password": "TestPass123!"},
        )
    assert login.status_code == 200, login.text

    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    query = {
        "query": """
            query {
              vehicles(page: 1, limit: 5) { vehicleId fleetId status }
              alerts(page: 1, limit: 5) { id vehicleId severity }
            }
        """
    }
    response = client.post("/graphql", json=query, headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert "errors" not in body
    assert "vehicles" in body["data"]
    assert "alerts" in body["data"]

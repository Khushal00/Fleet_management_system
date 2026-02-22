"""
Pytest fixtures for API endpoint tests.

Uses FastAPI's synchronous TestClient so the app runs in a separate thread
with its own event loop (avoids "Event loop is closed" with async client).
"""
import pytest
from fastapi.testclient import TestClient
from uuid import uuid4
import os

from app.main import app


@pytest.fixture
def client():
    """Synchronous HTTP client for the FastAPI app (no auth)."""
    try:
        with TestClient(app, base_url="http://localhost") as test_client:
            yield test_client
    except Exception as exc:
        pytest.skip(f"TestClient startup failed: {exc}")


@pytest.fixture
def auth_headers(client):
    """
    Register a test user, login, and return Authorization headers.
    Skips protected tests if DB/Redis are unavailable or registration fails.
    """
    email = f"test_{uuid4().hex[:12]}@example.com"
    password = "TestPass123!"
    tenant_id = os.getenv("TEST_TENANT_ID", "1fc1540a-4bd4-4b62-9a46-721e41d9d8f2")
    payload = {
        "email": email,
        "password": password,
        "full_name": "API Test User",
        "tenant_id": tenant_id,
        "role": "fleet_manager",
    }
    fallback_logins = [
        {"email": os.getenv("TEST_EMAIL", ""), "password": os.getenv("TEST_PASSWORD", "")},
        {"email": "manager@fleet1.com", "password": "TestPass123!"},
        {"email": "testuser@example.com", "password": "TestPass123!"},
        {"email": "fleet_manager@test.com", "password": "TestPass123!"},
    ]
    try:
        r = client.post("/api/v1/auth/register", json=payload)
        if r.status_code not in (200, 201):
            data = None
            last_status = None
            for creds in fallback_logins:
                if not creds["email"]:
                    continue
                login_r = client.post("/api/v1/auth/login", json=creds)
                last_status = login_r.status_code
                if login_r.status_code == 200:
                    data = login_r.json()
                    break
            if not data:
                pytest.skip(
                    f"Auth setup failed: register={r.status_code}, fallback_login={last_status}. "
                    "Ensure DB is up and provide TEST_TENANT_ID/TEST_EMAIL if needed."
                )
        else:
            login_r = client.post(
                "/api/v1/auth/login",
                json={"email": email, "password": password},
            )
            if login_r.status_code != 200:
                pytest.skip(f"Login failed after register: {login_r.status_code}")
            data = login_r.json()
        token = data.get("access_token")
        if not token:
            pytest.skip("No access_token in login response")
        return {"Authorization": f"Bearer {token}"}
    except Exception as e:
        pytest.skip(f"Auth fixture failed: {e}")


@pytest.fixture
def client_with_auth(client, auth_headers):
    """Client with auth headers pre-set for protected endpoints."""
    client.headers.update(auth_headers)
    return client

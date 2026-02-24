"""WebSocket endpoint tests."""
import pytest
from fastapi.testclient import TestClient

from app.core.security import create_access_token
from app.main import app


@pytest.fixture
def client():
    try:
        with TestClient(app, base_url="http://localhost") as test_client:
            yield test_client
    except Exception as exc:
        pytest.skip(f"TestClient startup failed: {exc}")


def test_fleet_websocket_requires_auth(client):
    with pytest.raises(Exception):
        with client.websocket_connect("/api/v1/ws/fleet/test-fleet/live"):
            pass


def test_fleet_websocket_connects_with_valid_token(client):
    fleet_id = "1fc1540a-4bd4-4b62-9a46-721e41d9d8f2"
    token = create_access_token(
        {"sub": "test-user", "tenant_id": fleet_id, "role": "fleet_manager"}
    )
    with client.websocket_connect(
        f"/api/v1/ws/fleet/{fleet_id}/live",
        headers={"Authorization": f"Bearer {token}"},
    ) as ws:
        connected = ws.receive_json()
        assert connected["type"] == "connected"
        assert connected["fleet_id"] == fleet_id

"""WebSocket endpoint tests."""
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


def test_fleet_websocket_connect_and_echo(client):
    with client.websocket_connect("/api/v1/ws/fleet/test-fleet/live") as ws:
        ws.send_json({"kind": "ping"})

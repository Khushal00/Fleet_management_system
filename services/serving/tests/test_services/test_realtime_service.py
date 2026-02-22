"""Tests for realtime Pub/Sub fanout service."""
import pytest

from app.services.realtime_service import RealtimeService


def test_extract_fleet_id():
    assert RealtimeService._extract_fleet_id("fleet:abc123:telemetry") == "abc123"
    assert RealtimeService._extract_fleet_id(b"fleet:tenant-1:alerts") == "tenant-1"
    assert RealtimeService._extract_fleet_id("invalid:channel") is None


@pytest.mark.asyncio
async def test_handle_pubsub_message_broadcasts(monkeypatch):
    service = RealtimeService()
    captured = {}

    async def fake_broadcast(fleet_id, message):
        captured["fleet_id"] = fleet_id
        captured["message"] = message

    monkeypatch.setattr(
        "app.services.realtime_service.ws_manager.broadcast",
        fake_broadcast,
    )

    await service._handle_pubsub_message(
        {
            "type": "message",
            "channel": "fleet:test-fleet:telemetry",
            "data": '{"type":"telemetry","vehicle_id":"v1"}',
        }
    )

    assert captured["fleet_id"] == "test-fleet"
    assert captured["message"]["type"] == "realtime"
    assert captured["message"]["channel"] == "fleet:test-fleet:telemetry"
    assert captured["message"]["data"]["type"] == "telemetry"


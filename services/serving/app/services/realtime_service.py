"""
Realtime service: subscribes to Redis Pub/Sub and fans out updates to WebSocket clients.
"""
import asyncio
from datetime import datetime
import json
import logging
import time
from collections import defaultdict, deque
from typing import Any, Optional

from app.core.redis import get_redis
from app.services.websocket_manager import ws_manager

logger = logging.getLogger(__name__)


class RealtimeService:
    """
    Subscribes to ingestion channels and forwards messages to fleet websocket rooms.
    """

    CHANNEL_PATTERNS = ("fleet:*:telemetry", "fleet:*:alerts")

    def __init__(self):
        self.redis = None
        self.pubsub = None
        self._task: Optional[asyncio.Task] = None
        self._aggregate_task: Optional[asyncio.Task] = None
        self._running = False
        self._fleet_state = defaultdict(
            lambda: {
                "telemetry_5s": deque(),
                "telemetry_60s": deque(),
                "recent_incidents_5m": deque(),
                "latest_vehicle_state": {},
                "open_incidents": {},
            }
        )

    async def start(self) -> None:
        if self._task and not self._task.done():
            return

        self.redis = await get_redis()
        self.pubsub = self.redis.pubsub()
        await self.pubsub.psubscribe(*self.CHANNEL_PATTERNS)

        self._running = True
        self._task = asyncio.create_task(self._listen_loop())
        self._aggregate_task = asyncio.create_task(self._aggregate_loop())
        logger.info("✅ Realtime service subscribed to Redis Pub/Sub channels")

    async def stop(self) -> None:
        self._running = False

        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

        if self._aggregate_task and not self._aggregate_task.done():
            self._aggregate_task.cancel()
            try:
                await self._aggregate_task
            except asyncio.CancelledError:
                pass

        if self.pubsub is not None:
            try:
                await self.pubsub.punsubscribe(*self.CHANNEL_PATTERNS)
                await self.pubsub.close()
            except Exception:
                pass

        self.pubsub = None
        self._task = None
        self._aggregate_task = None

    async def _listen_loop(self) -> None:
        if self.pubsub is None:
            return

        try:
            async for message in self.pubsub.listen():
                if not self._running:
                    break
                await self._handle_pubsub_message(message)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.error(f"Realtime listener stopped with error: {exc}")

    @staticmethod
    def _extract_fleet_id(channel: Any) -> Optional[str]:
        if isinstance(channel, (bytes, bytearray)):
            channel = channel.decode("utf-8", errors="ignore")
        if not isinstance(channel, str):
            return None

        # Expected format: fleet:{fleet_id}:telemetry|alerts
        parts = channel.split(":")
        if len(parts) >= 3 and parts[0] == "fleet" and parts[1]:
            return parts[1]
        return None

    async def _handle_pubsub_message(self, message: dict) -> None:
        msg_type = message.get("type")
        if msg_type not in {"message", "pmessage"}:
            return

        channel = message.get("channel")
        fleet_id = self._extract_fleet_id(channel)
        if not fleet_id:
            return

        raw_data = message.get("data")
        if isinstance(raw_data, (bytes, bytearray)):
            raw_data = raw_data.decode("utf-8", errors="ignore")

        payload: Any
        if isinstance(raw_data, str):
            try:
                payload = json.loads(raw_data)
            except Exception:
                payload = {"raw": raw_data}
        else:
            payload = raw_data

        channel_name = channel.decode("utf-8", errors="ignore") if isinstance(channel, (bytes, bytearray)) else str(channel)
        self._update_aggregate_state(fleet_id=fleet_id, payload=payload)
        await ws_manager.broadcast(
            fleet_id,
            {
                "type": "realtime",
                "channel": channel_name,
                "data": payload,
            },
        )

    def _update_aggregate_state(self, fleet_id: str, payload: Any) -> None:
        if not isinstance(payload, dict):
            return

        now = time.time()
        state = self._fleet_state[fleet_id]
        payload_type = payload.get("type")

        if payload_type == "telemetry":
            vehicle_id = payload.get("vehicle_id")
            state["telemetry_5s"].append((now, vehicle_id))
            state["telemetry_60s"].append((now, vehicle_id))
            if vehicle_id:
                is_moving = bool((payload.get("vehicle_state") or {}).get("is_moving"))
                state["latest_vehicle_state"][vehicle_id] = {
                    "is_moving": is_moving,
                    "last_seen": now,
                }
            return

        if payload_type == "alert":
            action = str(payload.get("event_action") or ("resolved" if payload.get("resolved") else "opened")).lower()
            severity = str(payload.get("severity") or "warning").lower()
            vehicle_id = str(payload.get("vehicle_id") or "")
            alert_type = str(payload.get("alert_type") or "")
            if vehicle_id and alert_type:
                key = f"{vehicle_id}:{alert_type}"
                if action == "resolved":
                    state["open_incidents"].pop(key, None)
                else:
                    state["open_incidents"][key] = severity
            state["recent_incidents_5m"].append((now, action, severity))

    @staticmethod
    def _trim_deque_by_age(dq: deque, now_ts: float, age_seconds: float) -> None:
        while dq and (now_ts - dq[0][0]) > age_seconds:
            dq.popleft()

    async def _aggregate_loop(self) -> None:
        while self._running:
            await asyncio.sleep(5)
            now = time.time()
            connected_fleets = ws_manager.active_fleet_ids()
            for fleet_id in connected_fleets:
                state = self._fleet_state[fleet_id]
                self._trim_deque_by_age(state["telemetry_5s"], now, 5)
                self._trim_deque_by_age(state["telemetry_60s"], now, 60)
                self._trim_deque_by_age(state["recent_incidents_5m"], now, 300)

                # Drop stale vehicle state entries older than 5 minutes.
                stale_vehicle_ids = [
                    vid for vid, snap in state["latest_vehicle_state"].items()
                    if (now - float(snap.get("last_seen", 0))) > 300
                ]
                for vid in stale_vehicle_ids:
                    state["latest_vehicle_state"].pop(vid, None)

                telemetry_5s = list(state["telemetry_5s"])
                telemetry_60s = list(state["telemetry_60s"])
                incidents_5m = list(state["recent_incidents_5m"])

                unique_vehicles_5s = {row[1] for row in telemetry_5s if row[1]}
                unique_vehicles_60s = {row[1] for row in telemetry_60s if row[1]}
                moving_now = sum(1 for snap in state["latest_vehicle_state"].values() if snap.get("is_moving"))
                open_incidents = state["open_incidents"]
                open_critical = sum(1 for sev in open_incidents.values() if sev == "critical")
                new_incidents_5m = sum(1 for _, action, _ in incidents_5m if action == "opened")
                resolved_incidents_5m = sum(1 for _, action, _ in incidents_5m if action == "resolved")

                aggregate = {
                    "type": "aggregate",
                    "fleet_id": fleet_id,
                    "window_sec": 5,
                    "timestamp": datetime.utcnow().isoformat() + "Z",
                    "metrics": {
                        "telemetry_events_5s": len(telemetry_5s),
                        "telemetry_events_60s": len(telemetry_60s),
                        "throughput_msg_per_sec": round(len(telemetry_5s) / 5.0, 2),
                        "vehicles_reporting_5s": len(unique_vehicles_5s),
                        "vehicles_reporting_60s": len(unique_vehicles_60s),
                        "vehicles_moving_now": moving_now,
                        "open_incidents": len(open_incidents),
                        "open_critical_incidents": open_critical,
                        "new_incidents_5m": new_incidents_5m,
                        "resolved_incidents_5m": resolved_incidents_5m,
                    },
                }
                await ws_manager.broadcast(fleet_id, aggregate)


realtime_service = RealtimeService()

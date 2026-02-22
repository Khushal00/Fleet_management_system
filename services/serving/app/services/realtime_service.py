"""
Realtime service: subscribes to Redis Pub/Sub and fans out updates to WebSocket clients.
"""
import asyncio
import json
import logging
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
        self._running = False

    async def start(self) -> None:
        if self._task and not self._task.done():
            return

        self.redis = await get_redis()
        self.pubsub = self.redis.pubsub()
        await self.pubsub.psubscribe(*self.CHANNEL_PATTERNS)

        self._running = True
        self._task = asyncio.create_task(self._listen_loop())
        logger.info("✅ Realtime service subscribed to Redis Pub/Sub channels")

    async def stop(self) -> None:
        self._running = False

        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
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
        await ws_manager.broadcast(
            fleet_id,
            {
                "type": "realtime",
                "channel": channel_name,
                "data": payload,
            },
        )


realtime_service = RealtimeService()


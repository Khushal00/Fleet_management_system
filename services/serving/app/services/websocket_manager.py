"""
WebSocket connection manager for real-time broadcast.
"""
from collections import defaultdict
from typing import Dict, List
from fastapi import WebSocket


class WebSocketManager:
    """
    Keeps active websocket connections grouped by fleet_id.
    """

    def __init__(self) -> None:
        self._connections: Dict[str, List[WebSocket]] = defaultdict(list)

    async def connect(self, fleet_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections[fleet_id].append(websocket)

    def disconnect(self, fleet_id: str, websocket: WebSocket) -> None:
        if websocket in self._connections[fleet_id]:
            self._connections[fleet_id].remove(websocket)
        if not self._connections[fleet_id]:
            self._connections.pop(fleet_id, None)

    async def broadcast(self, fleet_id: str, message: dict) -> None:
        stale: List[WebSocket] = []
        for connection in self._connections.get(fleet_id, []):
            try:
                await connection.send_json(message)
            except Exception:
                stale.append(connection)
        for connection in stale:
            self.disconnect(fleet_id, connection)

    def active_fleet_ids(self) -> List[str]:
        return list(self._connections.keys())


ws_manager = WebSocketManager()

"""
WebSocket endpoints for realtime updates.
"""
from datetime import datetime
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.services.websocket_manager import ws_manager

router = APIRouter()


async def _fleet_stream_impl(websocket: WebSocket, fleet_id: str):
    """
    Bi-directional websocket for a fleet.
    Client can send payloads which are echoed back to connected clients.
    """
    await ws_manager.connect(fleet_id, websocket)
    try:
        await websocket.send_json(
            {
                "type": "connected",
                "fleet_id": fleet_id,
                "timestamp": datetime.utcnow().isoformat() + "Z",
            }
        )
        while True:
            payload = await websocket.receive_json()
            await ws_manager.broadcast(
                fleet_id,
                {
                    "type": "message",
                    "fleet_id": fleet_id,
                    "payload": payload,
                    "timestamp": datetime.utcnow().isoformat() + "Z",
                },
            )
    except WebSocketDisconnect:
        ws_manager.disconnect(fleet_id, websocket)
    except Exception:
        ws_manager.disconnect(fleet_id, websocket)


@router.websocket("/fleet/{fleet_id}")
async def fleet_stream_legacy(websocket: WebSocket, fleet_id: str):
    """
    Backward-compatible websocket route.
    """
    await _fleet_stream_impl(websocket, fleet_id)


@router.websocket("/fleet/{fleet_id}/live")
async def fleet_stream_live(websocket: WebSocket, fleet_id: str):
    """
    Plan-aligned websocket route for live fleet updates.
    """
    await _fleet_stream_impl(websocket, fleet_id)

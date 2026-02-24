"""
WebSocket endpoints for realtime updates.
"""
from datetime import datetime
from typing import Any, Dict, Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.security import extract_token_from_header, verify_token
from app.services.websocket_manager import ws_manager

router = APIRouter()


async def _authenticate_websocket(websocket: WebSocket, fleet_id: str) -> Optional[Dict[str, Any]]:
    """
    Validate JWT for websocket clients and enforce tenant-level access.
    """
    auth_header = websocket.headers.get("Authorization")
    token = extract_token_from_header(auth_header)
    if not token:
        token = websocket.query_params.get("token")

    if not token:
        await websocket.close(code=1008, reason="Missing authentication token")
        return None

    try:
        payload = verify_token(token)
    except ValueError:
        await websocket.close(code=1008, reason="Invalid or expired token")
        return None

    tenant_id = str(payload.get("tenant_id", ""))
    if tenant_id != fleet_id:
        await websocket.close(code=1008, reason="Fleet access denied")
        return None

    return payload


async def _fleet_stream_impl(websocket: WebSocket, fleet_id: str):
    """
    Receive-only websocket for a fleet.
    Server pushes realtime payloads from Redis Pub/Sub fanout.
    """
    payload = await _authenticate_websocket(websocket, fleet_id)
    if payload is None:
        return

    await ws_manager.connect(fleet_id, websocket)
    try:
        await websocket.send_json(
            {
                "type": "connected",
                "fleet_id": fleet_id,
                "user_id": payload.get("sub"),
                "timestamp": datetime.utcnow().isoformat() + "Z",
            }
        )
        while True:
            # Keep connection open; ignore client messages.
            await websocket.receive_text()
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

"""
WebSocket log stream endpoint.

Real-time log delivery is handled by the logging WebSocket handler
(see app/backend/core/logging_config.py); this module only exposes the
``/ws/log`` endpoint that clients connect to.
"""
from __future__ import annotations

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.backend.services.stats import broadcast_stats
from app.backend.websocket.manager import manager

router = APIRouter()


@router.websocket("/ws/log")
async def ws_log(websocket: WebSocket) -> None:
    """WebSocket endpoint: receive real-time log broadcasts"""
    await manager.connect(websocket)
    # New connection changes the online count; tell everyone (incl. this client).
    await broadcast_stats()
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        await manager.disconnect(websocket)
        await broadcast_stats()

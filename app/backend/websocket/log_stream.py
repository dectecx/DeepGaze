"""
WebSocket log stream.
WSLogStream intercepts stdout (print) and broadcasts to the frontend via WebSocket in real time.
"""
from __future__ import annotations

import asyncio
from typing import Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.backend.websocket.manager import manager

router = APIRouter()


class WSLogStream:
    """Forward print output to all WebSocket clients (thread-safe)"""

    def __init__(self, level: str = "info", loop: Optional[asyncio.AbstractEventLoop] = None) -> None:
        self.level = level
        self._loop = loop

    def write(self, text: str) -> None:
        text = text.rstrip()
        if not text:
            return
        if self._loop and self._loop.is_running():
            asyncio.run_coroutine_threadsafe(
                manager.broadcast({"type": "log", "level": self.level, "text": text}),
                self._loop,
            )

    def flush(self) -> None:
        pass


@router.websocket("/ws/log")
async def ws_log(websocket: WebSocket) -> None:
    """WebSocket endpoint: receive real-time log broadcasts"""
    await manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)

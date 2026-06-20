"""
WebSocket Log 串流
WSLogStream 攔截 stdout（print），透過 WebSocket 即時廣播至前端。
"""
from __future__ import annotations

import asyncio
from typing import Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.backend.websocket.manager import manager

router = APIRouter()


class WSLogStream:
    """將 print 輸出轉發至所有 WebSocket 客戶端（執行緒安全）"""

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
    """WebSocket 端點：接收即時 Log 廣播"""
    await manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)

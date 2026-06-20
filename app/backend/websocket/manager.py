"""
WebSocket connection pool manager
"""
from __future__ import annotations

import asyncio

from fastapi import WebSocket


class ConnectionManager:
    """Manage all WebSocket connections.

    A single ``asyncio.Lock`` serializes broadcasts and guards the connection
    list, so frames never interleave on one socket and ``active`` cannot mutate
    while a broadcast is iterating it. All broadcasts originate from the main
    event loop (worker threads marshal them via ``run_coroutine_threadsafe``).
    """

    def __init__(self) -> None:
        self.active: list[WebSocket] = []
        self._lock = asyncio.Lock()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        async with self._lock:
            self.active.append(ws)

    async def disconnect(self, ws: WebSocket) -> None:
        async with self._lock:
            if ws in self.active:
                self.active.remove(ws)

    async def broadcast(self, message: dict) -> None:
        async with self._lock:
            if not self.active:
                return
            dead: list[WebSocket] = []
            for ws in self.active:
                try:
                    await ws.send_json(message)
                except Exception:
                    dead.append(ws)
            for ws in dead:
                self.active.remove(ws)


# Global singleton
manager = ConnectionManager()

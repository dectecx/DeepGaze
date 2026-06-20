"""
WebSocket connection pool manager.

Each connection has its own bounded queue and a dedicated writer task:
- ``broadcast`` only enqueues (non-blocking), so a slow or stuck client never
  blocks other clients, ``connect``/``disconnect``, or the broadcasting loop.
- A single writer per socket serializes sends, so frames never interleave.
- The queue is bounded and drops the oldest message when full, capping memory.
- Sends are bounded by a timeout; a client that stalls past it is dropped.

All broadcasts originate from the main event loop (worker threads marshal them
via ``run_coroutine_threadsafe``).
"""
from __future__ import annotations

import asyncio

from fastapi import WebSocket

from app.backend.core.config import settings

_DEFAULT_QUEUE_MAXSIZE = 1000
_DEFAULT_SEND_TIMEOUT = 10.0


class _Connection:
    def __init__(self, ws: WebSocket, queue_maxsize: int) -> None:
        self.ws = ws
        self.queue: asyncio.Queue[dict] = asyncio.Queue(maxsize=queue_maxsize)
        self.task: asyncio.Task | None = None

    def enqueue(self, message: dict) -> None:
        """Queue a message, dropping the oldest if the queue is full (never blocks)."""
        if self.queue.full():
            try:
                self.queue.get_nowait()
            except asyncio.QueueEmpty:
                pass
        try:
            self.queue.put_nowait(message)
        except asyncio.QueueFull:
            pass


class ConnectionManager:
    """Manage all WebSocket connections with per-client queued, serialized sends."""

    def __init__(
        self,
        queue_maxsize: int = _DEFAULT_QUEUE_MAXSIZE,
        send_timeout: float = _DEFAULT_SEND_TIMEOUT,
    ) -> None:
        self._conns: dict[WebSocket, _Connection] = {}
        self._lock = asyncio.Lock()
        self._queue_maxsize = queue_maxsize
        self._send_timeout = send_timeout

    def online_count(self) -> int:
        """Number of currently connected clients (best-effort, lock-free read)."""
        return len(self._conns)

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        conn = _Connection(ws, self._queue_maxsize)
        async with self._lock:
            self._conns[ws] = conn
            conn.task = asyncio.create_task(self._writer(conn))

    async def disconnect(self, ws: WebSocket) -> None:
        conn = await self._drop(ws)
        if conn and conn.task:
            conn.task.cancel()

    async def broadcast(self, message: dict) -> None:
        async with self._lock:
            conns = list(self._conns.values())
        for conn in conns:
            conn.enqueue(message)

    async def _drop(self, ws: WebSocket) -> _Connection | None:
        async with self._lock:
            return self._conns.pop(ws, None)

    async def _writer(self, conn: _Connection) -> None:
        """Drain one connection's queue, sending serially with a per-send timeout."""
        try:
            while True:
                message = await conn.queue.get()
                try:
                    await asyncio.wait_for(conn.ws.send_json(message), self._send_timeout)
                except Exception:
                    # Send failed or timed out → drop this client and stop.
                    await self._drop(conn.ws)
                    return
        except asyncio.CancelledError:
            pass


# Global singleton (queue depth / send timeout are deployment-configurable)
manager = ConnectionManager(
    queue_maxsize=settings.ws_log_queue_maxsize,
    send_timeout=settings.ws_send_timeout_seconds,
)

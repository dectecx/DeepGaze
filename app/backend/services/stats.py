"""
Live usage stats: combine the in-memory online count (WebSocket connections)
with the persisted cumulative counters, and broadcast them to all clients.
"""
from __future__ import annotations

from app.backend.services.stats_store import stats_store
from app.backend.websocket.manager import manager


def build_stats_payload() -> dict:
    """Assemble the `stats` WebSocket/HTTP payload from live + persisted data."""
    snap = stats_store.snapshot()
    return {
        "type": "stats",
        "online": manager.online_count(),
        "total_visits": snap["total_visits"],
        "total_analyses": snap["total_analyses"],
    }


async def broadcast_stats() -> None:
    """Push the current stats to every connected client."""
    await manager.broadcast(build_stats_payload())

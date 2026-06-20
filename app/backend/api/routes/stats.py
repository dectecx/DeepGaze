"""
Usage stats routes: current online count + cumulative visits/analyses.
"""
from __future__ import annotations

from fastapi import APIRouter

from app.backend.schemas.responses import StatsResponse
from app.backend.services.stats import broadcast_stats
from app.backend.services.stats_store import stats_store
from app.backend.websocket.manager import manager

router = APIRouter()


@router.get("/stats", response_model=StatsResponse)
async def get_stats() -> StatsResponse:
    """Current online count plus cumulative visit/analysis counters."""
    return StatsResponse(online=manager.online_count(), **stats_store.snapshot())


@router.post("/stats/visit", response_model=StatsResponse)
async def record_visit() -> StatsResponse:
    """Record one page visit; client dedupes (e.g. 4h window) before calling."""
    snap = await stats_store.add_visit()
    await broadcast_stats()
    return StatsResponse(online=manager.online_count(), **snap)

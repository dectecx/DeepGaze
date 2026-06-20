"""
Persistent usage counters (cumulative visits + analyzed images).

Counters live in memory and are persisted to a small JSON file. All mutations
go through a single ``asyncio.Lock`` so concurrent requests on the event loop
are serialized, and the file is written atomically (temp file + ``os.replace``)
so a crash mid-write never leaves a corrupt JSON behind.

Note: this is safe for a single uvicorn worker (the default). Running multiple
worker processes would need a shared store (SQLite/Redis); see docs/api.md.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
from pathlib import Path

logger = logging.getLogger("dg.stats")


class StatsStore:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = asyncio.Lock()
        self._visits = 0
        self._analyses = 0

    async def load(self) -> None:
        """Load counters from disk once at startup (missing/corrupt → zeros)."""
        async with self._lock:
            data = await asyncio.to_thread(self._read)
            self._visits = max(0, int(data.get("total_visits", 0)))
            self._analyses = max(0, int(data.get("total_analyses", 0)))
            logger.info(
                f"[stats] Loaded counters: {self._visits} visits, {self._analyses} analyses"
            )

    def _read(self) -> dict:
        try:
            return json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _persist(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_name(self._path.name + ".tmp")
        tmp.write_text(
            json.dumps({"total_visits": self._visits, "total_analyses": self._analyses}),
            encoding="utf-8",
        )
        os.replace(tmp, self._path)

    async def add_visit(self, n: int = 1) -> dict:
        async with self._lock:
            self._visits += n
            await asyncio.to_thread(self._persist)
            return self.snapshot()

    async def add_analyses(self, n: int = 1) -> dict:
        if n <= 0:
            return self.snapshot()
        async with self._lock:
            self._analyses += n
            await asyncio.to_thread(self._persist)
            return self.snapshot()

    def snapshot(self) -> dict:
        return {"total_visits": self._visits, "total_analyses": self._analyses}


# Global singleton (path injected lazily to avoid import-time settings coupling)
from app.backend.core.config import settings  # noqa: E402

stats_store = StatsStore(settings.stats_file)

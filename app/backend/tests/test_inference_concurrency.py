"""Tests for the inference concurrency guard (_run_guarded)."""
from __future__ import annotations

import asyncio
import threading
import time

from app.backend.api.routes import inference as inference_route


def _make_worker():
    """Return (work_fn, peek) tracking observed max concurrency across threads."""
    lock = threading.Lock()
    state = {"current": 0, "max": 0}

    def work():
        with lock:
            state["current"] += 1
            state["max"] = max(state["max"], state["current"])
        time.sleep(0.05)
        with lock:
            state["current"] -= 1
        return "ok"

    return work, state


def test_guarded_returns_result(monkeypatch):
    monkeypatch.setattr(inference_route, "_inference_semaphore", asyncio.Semaphore(1))
    work, _ = _make_worker()
    result = asyncio.run(inference_route._run_guarded(work))
    assert result == "ok"


def test_guarded_serializes_with_capacity_one(monkeypatch):
    monkeypatch.setattr(inference_route, "_inference_semaphore", asyncio.Semaphore(1))
    work, state = _make_worker()

    async def scenario():
        return await asyncio.gather(*[inference_route._run_guarded(work) for _ in range(3)])

    results = asyncio.run(scenario())
    assert results == ["ok", "ok", "ok"]
    assert state["max"] == 1


def test_guarded_allows_configured_concurrency(monkeypatch):
    monkeypatch.setattr(inference_route, "_inference_semaphore", asyncio.Semaphore(2))
    work, state = _make_worker()

    async def scenario():
        return await asyncio.gather(*[inference_route._run_guarded(work) for _ in range(4)])

    asyncio.run(scenario())
    assert state["max"] == 2

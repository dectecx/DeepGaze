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


def test_batch_releases_slot_between_images(monkeypatch):
    """A per-image guarded batch must let a single request interleave.

    With capacity 1, a batch that acquired the slot first should release it
    between images so a queued single request runs before the batch's last
    image, instead of waiting for the whole batch to finish.
    """
    monkeypatch.setattr(inference_route, "_inference_semaphore", asyncio.Semaphore(1))
    order: list[str] = []

    def _work(label: str):
        def run():
            time.sleep(0.02)
            return label
        return run

    async def batch():
        for i in range(4):
            order.append(await inference_route._run_guarded(_work(f"b{i}")))

    async def single():
        await asyncio.sleep(0.005)  # let the batch grab the slot first
        order.append(await inference_route._run_guarded(_work("single")))

    async def scenario():
        await asyncio.gather(batch(), single())

    asyncio.run(scenario())

    assert "single" in order
    assert order.index("single") < order.index("b3")

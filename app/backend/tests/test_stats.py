"""Tests for usage stats: store persistence + HTTP endpoints."""
from __future__ import annotations

import asyncio

from fastapi.testclient import TestClient

from app.backend.main import app
from app.backend.services.stats_store import StatsStore, stats_store


def _client() -> TestClient:
    return TestClient(app, raise_server_exceptions=False)


def test_get_stats_returns_counters():
    resp = _client().get("/api/stats")
    assert resp.status_code == 200
    body = resp.json()
    assert set(body) == {"online", "total_visits", "total_analyses"}
    assert body["online"] >= 0


def test_record_visit_increments_total():
    client = _client()
    before = client.get("/api/stats").json()["total_visits"]
    after = client.post("/api/stats/visit").json()["total_visits"]
    assert after == before + 1


def test_store_persists_and_reloads(tmp_path):
    path = tmp_path / "stats.json"
    store = StatsStore(path)

    async def _exercise() -> None:
        await store.add_visit()
        await store.add_visit()
        await store.add_analyses(3)

    asyncio.run(_exercise())
    assert path.exists()

    reloaded = StatsStore(path)
    asyncio.run(reloaded.load())
    assert reloaded.snapshot() == {"total_visits": 2, "total_analyses": 3}


def test_store_add_analyses_ignores_non_positive(tmp_path):
    store = StatsStore(tmp_path / "stats.json")
    asyncio.run(store.add_analyses(0))
    asyncio.run(store.add_analyses(-5))
    assert store.snapshot()["total_analyses"] == 0


def test_store_recovers_from_corrupt_file(tmp_path):
    path = tmp_path / "stats.json"
    path.write_text("{ not valid json", encoding="utf-8")
    store = StatsStore(path)
    asyncio.run(store.load())
    assert store.snapshot() == {"total_visits": 0, "total_analyses": 0}


def test_module_singleton_isolated_in_tests():
    # The autouse conftest fixture redirects the global store to a tmp file.
    assert stats_store._path.name == "stats.json"

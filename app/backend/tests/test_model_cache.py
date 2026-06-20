"""Tests for ModelLRUCache eviction and CUDA memory release hooks."""
from __future__ import annotations

from app.backend.services.model_cache import ModelLRUCache


def test_eviction_of_cuda_model_triggers_release(monkeypatch):
    cache = ModelLRUCache(max_size=1)
    cache._cache[("IIE", "cuda")] = object()  # pre-seed a cuda entry

    calls: list[int] = []
    monkeypatch.setattr(cache, "_free_cuda_memory", lambda: calls.append(1))
    monkeypatch.setattr(cache, "_load", lambda model_name, device: object())

    cache.get("I", "cpu")  # full cache -> evicts the cuda entry

    assert calls == [1]
    assert ("IIE", "cuda") not in cache._cache
    assert ("I", "cpu") in cache._cache


def test_eviction_of_cpu_model_does_not_release(monkeypatch):
    cache = ModelLRUCache(max_size=1)
    cache._cache[("IIE", "cpu")] = object()

    calls: list[int] = []
    monkeypatch.setattr(cache, "_free_cuda_memory", lambda: calls.append(1))
    monkeypatch.setattr(cache, "_load", lambda model_name, device: object())

    cache.get("I", "cpu")

    assert calls == []


def test_clear_with_cuda_model_triggers_release(monkeypatch):
    cache = ModelLRUCache(max_size=2)
    cache._cache[("IIE", "cuda")] = object()
    cache._cache[("I", "cpu")] = object()

    calls: list[int] = []
    monkeypatch.setattr(cache, "_free_cuda_memory", lambda: calls.append(1))

    cache.clear()

    assert calls == [1]
    assert cache.size == 0


def test_clear_cpu_only_does_not_release(monkeypatch):
    cache = ModelLRUCache(max_size=2)
    cache._cache[("I", "cpu")] = object()

    calls: list[int] = []
    monkeypatch.setattr(cache, "_free_cuda_memory", lambda: calls.append(1))

    cache.clear()

    assert calls == []
    assert cache.size == 0


def test_free_cuda_memory_noop_without_gpu():
    # On a CPU-only machine this must run without raising.
    ModelLRUCache(max_size=1)._free_cuda_memory()

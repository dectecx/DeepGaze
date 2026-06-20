"""Tests for inference route guards (device availability)."""
from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

from app.backend.api.routes import inference as inference_route
from app.backend.main import app


def _client() -> TestClient:
    return TestClient(app, raise_server_exceptions=False)


def test_infer_rejects_cuda_when_no_gpu(monkeypatch):
    monkeypatch.setattr(inference_route, "cuda_available", lambda: False)
    resp = _client().post("/api/infer", json={"file_id": str(uuid.uuid4()), "device": "cuda"})
    assert resp.status_code == 400
    assert "GPU" in resp.json()["error"]


def test_batch_rejects_cuda_when_no_gpu(monkeypatch):
    monkeypatch.setattr(inference_route, "cuda_available", lambda: False)
    resp = _client().post("/api/infer/batch", json={"file_ids": [str(uuid.uuid4())], "device": "cuda"})
    assert resp.status_code == 400
    assert "GPU" in resp.json()["error"]


def test_infer_cpu_passes_device_check(monkeypatch):
    # device check must not block cpu; with an unknown file_id it falls through to 404
    monkeypatch.setattr(inference_route, "cuda_available", lambda: False)
    resp = _client().post("/api/infer", json={"file_id": str(uuid.uuid4()), "device": "cpu"})
    assert resp.status_code == 404

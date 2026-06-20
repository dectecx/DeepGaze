"""Tests for upload delete route."""
from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

from app.backend.main import app
from app.backend.services.image_service import resolve_upload_path, save_upload


def _client() -> TestClient:
    return TestClient(app, raise_server_exceptions=False)


def test_delete_upload_removes_file(upload_dir):
    file_id, _ = save_upload(b"fake-image-bytes", ".png")
    assert resolve_upload_path(file_id) is not None

    resp = _client().delete(f"/api/uploads/{file_id}")
    assert resp.status_code == 200
    assert resp.json()["deleted"] is True
    assert resolve_upload_path(file_id) is None


def test_delete_upload_not_found(upload_dir):
    resp = _client().delete(f"/api/uploads/{uuid.uuid4()}")
    assert resp.status_code == 404


def test_delete_upload_rejects_invalid_id():
    resp = _client().delete("/api/uploads/not-a-uuid")
    assert resp.status_code in (404, 422)

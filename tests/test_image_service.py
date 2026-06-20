"""Tests for image_service helpers."""
from __future__ import annotations

from app.backend.services.image_service import resolve_upload_path
from tests.conftest import write_upload


def test_resolve_upload_path_found(upload_dir):
    write_upload(upload_dir / "abc123.png", b"img")
    path = resolve_upload_path("abc123")
    assert path is not None
    assert path.name == "abc123.png"


def test_resolve_upload_path_missing(upload_dir):
    assert resolve_upload_path("nonexistent-id") is None

"""Shared pytest fixtures for backend tests."""
from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Callable

import pytest


@pytest.fixture(autouse=True)
def isolate_stats_file(tmp_path, monkeypatch):
    """Redirect the persistent stats counter to a tmp file for every test."""
    from app.backend.services.stats_store import stats_store

    monkeypatch.setattr(stats_store, "_path", tmp_path / "stats.json")
    return stats_store


@pytest.fixture
def upload_dir(tmp_path, monkeypatch):
    """Isolated upload directory with test-friendly size limits."""
    from app.backend.core.config import settings

    directory = tmp_path / "uploads"
    directory.mkdir()
    monkeypatch.setattr(settings, "upload_dir", directory)
    monkeypatch.setattr(settings, "upload_max_total_mb", 100)
    monkeypatch.setattr(settings, "upload_max_file_mb", 20)
    monkeypatch.setattr(settings, "upload_ttl_hours", 24.0)
    return directory


@pytest.fixture
def write_upload() -> Callable[..., None]:
    """Return a helper that creates a file and optionally backdates its mtime."""

    def _write(path: Path, content: bytes = b"x", *, age_seconds: float = 0) -> None:
        path.write_bytes(content)
        if age_seconds > 0:
            old = time.time() - age_seconds
            os.utime(path, (old, old))

    return _write

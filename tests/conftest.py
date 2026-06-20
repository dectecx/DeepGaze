"""Shared pytest fixtures."""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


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


def write_upload(path: Path, content: bytes = b"x", *, age_seconds: float = 0) -> None:
    """Create a file and optionally backdate its mtime."""
    path.write_bytes(content)
    if age_seconds > 0:
        old = time.time() - age_seconds
        os.utime(path, (old, old))

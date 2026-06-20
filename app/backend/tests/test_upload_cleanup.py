"""Tests for upload cleanup and storage quota logic."""
from __future__ import annotations

import pytest

from app.backend.core.config import settings
from app.backend.services.upload_cleanup import (
    cleanup_by_age,
    enforce_size_cap,
    ensure_upload_capacity,
    run_cleanup,
    uploads_stats,
    validate_file_size,
)


def test_validate_file_size_accepts_within_limit():
    validate_file_size(1024)


def test_validate_file_size_rejects_oversized():
    limit = settings.upload_max_file_mb * 1024 * 1024
    with pytest.raises(ValueError, match="exceeds"):
        validate_file_size(limit + 1)


def test_cleanup_by_age_deletes_old_only(upload_dir, write_upload):
    write_upload(upload_dir / "old.bin", b"a" * 100, age_seconds=7200)
    write_upload(upload_dir / "new.bin", b"b" * 100, age_seconds=30)

    deleted, freed = cleanup_by_age(max_age_minutes=60)

    assert deleted == 1
    assert freed == 100
    assert (upload_dir / "old.bin").exists() is False
    assert (upload_dir / "new.bin").exists() is True


def test_cleanup_by_age_zero_deletes_all(upload_dir, write_upload):
    write_upload(upload_dir / "a.bin", b"x" * 50)
    write_upload(upload_dir / "b.bin", b"y" * 50)

    deleted, freed = cleanup_by_age(max_age_minutes=0)

    assert deleted == 2
    assert freed == 100
    assert uploads_stats() == (0, 0)


def test_enforce_size_cap_deletes_oldest_first(upload_dir, monkeypatch, write_upload):
    monkeypatch.setattr(settings, "upload_max_total_mb", 1)
    write_upload(upload_dir / "first.bin", b"a" * 600_000, age_seconds=100)
    write_upload(upload_dir / "second.bin", b"b" * 600_000, age_seconds=10)

    deleted, freed = enforce_size_cap()

    assert deleted == 1
    assert freed == 600_000
    assert (upload_dir / "first.bin").exists() is False
    assert (upload_dir / "second.bin").exists() is True
    _, total = uploads_stats()
    assert total <= 1024 * 1024


def test_enforce_size_cap_deletes_multiple_until_under_target(upload_dir, monkeypatch, write_upload):
    monkeypatch.setattr(settings, "upload_max_total_mb", 1)
    write_upload(upload_dir / "a.bin", b"a" * 600_000, age_seconds=300)
    write_upload(upload_dir / "b.bin", b"b" * 600_000, age_seconds=200)
    write_upload(upload_dir / "c.bin", b"c" * 600_000, age_seconds=100)

    deleted, freed = enforce_size_cap()

    assert deleted == 2
    assert freed == 1_200_000
    assert (upload_dir / "a.bin").exists() is False
    assert (upload_dir / "b.bin").exists() is False
    assert (upload_dir / "c.bin").exists() is True
    _, total = uploads_stats()
    assert total <= 1024 * 1024


def test_ensure_upload_capacity_frees_space(upload_dir, monkeypatch, write_upload):
    monkeypatch.setattr(settings, "upload_max_total_mb", 1)
    write_upload(upload_dir / "old.bin", b"x" * 900_000, age_seconds=3600)

    assert ensure_upload_capacity(200_000) is True
    _, total = uploads_stats()
    assert total + 200_000 <= 1024 * 1024


def test_ensure_upload_capacity_rejects_file_larger_than_cap(monkeypatch):
    monkeypatch.setattr(settings, "upload_max_total_mb", 1)
    assert ensure_upload_capacity(2 * 1024 * 1024) is False


def test_run_cleanup_age_then_size(upload_dir, monkeypatch, write_upload):
    monkeypatch.setattr(settings, "upload_max_total_mb", 1)
    write_upload(upload_dir / "stale.bin", b"s" * 400_000, age_seconds=7200)
    write_upload(upload_dir / "big1.bin", b"a" * 600_000, age_seconds=100)
    write_upload(upload_dir / "big2.bin", b"b" * 600_000, age_seconds=50)

    result = run_cleanup(max_age_minutes=60)

    assert result.deleted_count >= 2
    assert result.remaining_bytes <= 1024 * 1024
    assert (upload_dir / "stale.bin").exists() is False

"""
Upload directory cleanup and storage quota enforcement.
"""
from __future__ import annotations

import logging
import stat
import time
from dataclasses import dataclass
from pathlib import Path

from app.backend.core.config import settings

logger = logging.getLogger("dg.cleanup")


@dataclass
class CleanupResult:
    deleted_count: int
    freed_bytes: int
    remaining_count: int
    remaining_bytes: int


def _scan_files(upload_dir: Path | None = None) -> list[tuple[Path, int, float]]:
    """Return (path, size_bytes, mtime) for each regular file, oldest first.

    Performs a single ``stat()`` per file so callers can iterate in memory
    without re-listing or re-statting the directory.
    """
    root = upload_dir or settings.upload_dir
    if not root.is_dir():
        return []
    entries: list[tuple[Path, int, float]] = []
    for p in root.iterdir():
        try:
            st = p.stat()
        except OSError:
            continue
        if stat.S_ISREG(st.st_mode):
            entries.append((p, st.st_size, st.st_mtime))
    entries.sort(key=lambda e: e[2])
    return entries


def uploads_stats() -> tuple[int, int]:
    """Return (file_count, total_bytes) for the upload directory."""
    files = _scan_files()
    return len(files), sum(size for _, size, _ in files)


def max_total_bytes() -> int:
    return int(settings.upload_max_total_mb * 1024 * 1024)


def max_file_bytes() -> int:
    return int(settings.upload_max_file_mb * 1024 * 1024)


def validate_file_size(size: int) -> None:
    limit = max_file_bytes()
    if size > limit:
        raise ValueError(
            f"File exceeds {settings.upload_max_file_mb} MB limit "
            f"({size / (1024 * 1024):.1f} MB uploaded)"
        )


def enforce_size_cap(target_max_bytes: int | None = None) -> tuple[int, int]:
    """Delete oldest files until total size is at or below target_max_bytes.

    Scans the directory once and iterates in memory, decrementing the running
    total as files are removed (oldest first).
    """
    target = target_max_bytes if target_max_bytes is not None else max_total_bytes()
    files = _scan_files()
    total = sum(size for _, size, _ in files)
    deleted = 0
    freed = 0

    for path, size, _ in files:
        if total <= target:
            break
        try:
            path.unlink()
            deleted += 1
            freed += size
            total -= size
            logger.info(f"[cleanup] Deleted for size cap: {path.name}")
        except OSError as e:
            # Keep going: one undeletable file should not block reclaiming space.
            logger.warning(f"[cleanup] Failed to delete {path.name}: {e}")

    return deleted, freed


def cleanup_by_age(max_age_minutes: float) -> tuple[int, int]:
    """Delete files older than max_age_minutes. 0 deletes all uploads."""
    deleted = 0
    freed = 0
    now = time.time()
    cutoff = None if max_age_minutes <= 0 else now - max_age_minutes * 60

    for path, size, mtime in _scan_files():
        if cutoff is not None and mtime >= cutoff:
            continue
        try:
            path.unlink()
            deleted += 1
            freed += size
            logger.info(f"[cleanup] Deleted expired upload: {path.name}")
        except OSError as e:
            logger.warning(f"[cleanup] Failed to delete {path.name}: {e}")

    return deleted, freed


def ensure_upload_capacity(required_bytes: int) -> bool:
    """Free space by deleting oldest files until required_bytes can be stored."""
    validate_file_size(required_bytes)
    limit = max_total_bytes()
    if required_bytes > limit:
        return False

    _, total = uploads_stats()
    if total + required_bytes <= limit:
        return True

    enforce_size_cap(limit - required_bytes)
    _, total = uploads_stats()
    return total + required_bytes <= limit


def run_cleanup(
    max_age_minutes: float | None = None,
    enforce_size: bool = True,
) -> CleanupResult:
    """
    Run age-based cleanup, then enforce total size cap (oldest first).
    max_age_minutes=None uses settings.upload_ttl_hours; 0 deletes all files.
    """
    if max_age_minutes is None:
        max_age_minutes = settings.upload_ttl_hours * 60

    d_age, f_age = cleanup_by_age(max_age_minutes)
    d_size, f_size = enforce_size_cap() if enforce_size else (0, 0)

    count, total = uploads_stats()
    return CleanupResult(
        deleted_count=d_age + d_size,
        freed_bytes=f_age + f_size,
        remaining_count=count,
        remaining_bytes=total,
    )

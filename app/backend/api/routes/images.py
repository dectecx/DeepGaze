"""
Image management routes
"""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, File, HTTPException, Path, UploadFile

from app.backend.core.config import settings
from app.backend.schemas.requests import CleanupRequest, FileId
from app.backend.schemas.responses import (
    CleanupResponse,
    DeleteUploadResponse,
    ErrorResponse,
    UploadResponse,
    UploadsStatusResponse,
)
from app.backend.services.image_service import (
    delete_upload_file,
    save_upload,
    validate_and_prepare_upload,
)
from app.backend.services.upload_cleanup import (
    ensure_upload_capacity,
    max_file_bytes,
    max_total_bytes,
    run_cleanup,
    uploads_stats,
)
from app.backend.websocket.manager import manager

router = APIRouter()

_UPLOAD_CHUNK = 1024 * 1024  # 1 MB read chunks while streaming an upload


def _oversize_error() -> str:
    return f"File exceeds {settings.upload_max_file_mb} MB limit"


async def _broadcast_uploads_changed(
    reason: str,
    deleted_count: int | None = None,
    freed_bytes: int | None = None,
) -> None:
    """Tell every connected client the shared upload directory changed.

    The upload dir is shared across sessions, so a cleanup/delete/upload in one
    client must let the others refresh their storage panel (and surface a log
    for destructive cleanups) instead of showing stale usage.
    """
    count, total = uploads_stats()
    payload: dict = {
        "type": "uploads_changed",
        "reason": reason,
        "file_count": count,
        "total_bytes": total,
    }
    if deleted_count is not None:
        payload["deleted_count"] = deleted_count
    if freed_bytes is not None:
        payload["freed_bytes"] = freed_bytes
    await manager.broadcast(payload)


async def _read_capped(file: UploadFile, limit: int) -> bytes | None:
    """Stream the upload, aborting (return None) as soon as it exceeds limit.

    Bounds memory/disk use to at most limit + one chunk, instead of reading the
    whole (possibly huge) body before validating its size.
    """
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(_UPLOAD_CHUNK)
        if not chunk:
            break
        total += len(chunk)
        if total > limit:
            return None
        chunks.append(chunk)
    return b"".join(chunks)


def _uploads_status() -> UploadsStatusResponse:
    count, total = uploads_stats()
    cap = max_total_bytes()
    usage = (total / cap * 100) if cap else 0.0
    return UploadsStatusResponse(
        file_count=count,
        total_bytes=total,
        max_total_mb=settings.upload_max_total_mb,
        max_file_mb=settings.upload_max_file_mb,
        batch_max_files=settings.batch_max_files,
        usage_percent=round(min(usage, 100.0), 1),
        upload_ttl_hours=settings.upload_ttl_hours,
        upload_cleanup_interval_seconds=settings.upload_cleanup_interval_seconds,
    )


@router.get("/uploads/status", response_model=UploadsStatusResponse)
async def uploads_status() -> UploadsStatusResponse:
    """Query upload directory usage and configured limits."""
    return _uploads_status()


@router.post("/uploads/cleanup", response_model=CleanupResponse)
async def uploads_cleanup(payload: CleanupRequest) -> CleanupResponse:
    """Manually delete uploads older than max_age_minutes; 0 deletes all."""
    result = await asyncio.to_thread(
        run_cleanup,
        max_age_minutes=payload.max_age_minutes,
        enforce_size=True,
    )
    await _broadcast_uploads_changed(
        "cleanup",
        deleted_count=result.deleted_count,
        freed_bytes=result.freed_bytes,
    )
    return CleanupResponse(
        deleted_count=result.deleted_count,
        freed_bytes=result.freed_bytes,
        remaining_count=result.remaining_count,
        remaining_bytes=result.remaining_bytes,
    )


@router.delete(
    "/uploads/{file_id}",
    response_model=DeleteUploadResponse,
    responses={404: {"model": ErrorResponse}},
)
async def delete_upload(file_id: FileId = Path(..., description="file_id (UUID) returned by upload endpoint")) -> DeleteUploadResponse:
    """Delete a single uploaded image. Pending batch items should call this to cancel before inference runs."""
    deleted = await asyncio.to_thread(delete_upload_file, file_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Upload not found")
    await _broadcast_uploads_changed("delete")
    return DeleteUploadResponse(file_id=file_id)


@router.post(
    "/upload",
    response_model=UploadResponse,
    responses={
        400: {"model": ErrorResponse},
        413: {"model": ErrorResponse},
        507: {"model": ErrorResponse},
    },
)
async def upload_image(file: UploadFile = File(...)) -> UploadResponse:
    """Upload image; return file_id and preview base64"""
    limit = max_file_bytes()

    # Cheap early reject from the declared part size (when the client provides it)
    if file.size is not None and file.size > limit:
        raise HTTPException(status_code=413, detail=_oversize_error())

    # Authoritative guard: stream-read with a hard cap so a spoofed/missing size
    # cannot exhaust memory or disk before we validate.
    content = await _read_capped(file, limit)
    if content is None:
        raise HTTPException(status_code=413, detail=_oversize_error())

    # Decode the bytes once (preview + extension) and validate they are a real
    # image BEFORE writing anything to disk, so invalid content never leaves an
    # orphan file behind.
    try:
        image, preview, ext = await asyncio.to_thread(validate_and_prepare_upload, content)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid or unsupported image file")

    # Only reserve storage (may evict old files) once we know the upload is valid.
    if not ensure_upload_capacity(len(content)):
        raise HTTPException(
            status_code=507,
            detail=(
                f"Upload storage full ({settings.upload_max_total_mb} MB limit). "
                "Run cleanup or remove old files."
            ),
        )

    file_id, _ = await asyncio.to_thread(save_upload, content, ext)
    h, w = image.shape[:2]

    await _broadcast_uploads_changed("upload")

    return UploadResponse(
        file_id=file_id,
        filename=file.filename or "upload.png",
        width=w,
        height=h,
        preview=preview,
    )

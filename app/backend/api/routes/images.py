"""
Image management routes
"""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, File, UploadFile
from fastapi.responses import JSONResponse

from app.backend.core.config import settings
from app.backend.schemas.requests import CleanupRequest
from app.backend.schemas.responses import CleanupResponse, UploadResponse, UploadsStatusResponse
from app.backend.services.image_service import make_preview, save_upload
from app.backend.services.upload_cleanup import (
    ensure_upload_capacity,
    max_total_bytes,
    run_cleanup,
    uploads_stats,
    validate_file_size,
)

router = APIRouter()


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
    return CleanupResponse(
        deleted_count=result.deleted_count,
        freed_bytes=result.freed_bytes,
        remaining_count=result.remaining_count,
        remaining_bytes=result.remaining_bytes,
    )


@router.post("/upload", response_model=UploadResponse)
async def upload_image(file: UploadFile = File(...)) -> UploadResponse | JSONResponse:
    """Upload image; return file_id and preview base64"""
    content = await file.read()

    try:
        validate_file_size(len(content))
    except ValueError as e:
        return JSONResponse(status_code=413, content={"error": str(e)})

    if not ensure_upload_capacity(len(content)):
        return JSONResponse(
            status_code=507,
            content={
                "error": (
                    f"Upload storage full ({settings.upload_max_total_mb} MB limit). "
                    "Run cleanup or remove old files."
                ),
            },
        )

    file_id, dest = save_upload(content, file.filename or "upload.png")
    image, preview = make_preview(content)
    h, w = image.shape[:2]

    return UploadResponse(
        file_id=file_id,
        filename=file.filename or "upload.png",
        width=w,
        height=h,
        preview=preview,
        path=str(dest),
    )

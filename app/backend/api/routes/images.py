"""
Image management routes
"""
from __future__ import annotations

from fastapi import APIRouter, File, UploadFile

from app.backend.schemas.responses import UploadResponse
from app.backend.services.image_service import make_preview, save_upload

router = APIRouter()


@router.post("/upload", response_model=UploadResponse)
async def upload_image(file: UploadFile = File(...)) -> UploadResponse:
    """Upload image; return file_id and preview base64"""
    content = await file.read()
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

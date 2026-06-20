"""
Response schemas (Pydantic v2)
"""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str = "ok"


class SystemResponse(BaseModel):
    cuda_available: bool
    cuda_device: Optional[str] = None
    python_version: str
    torch_version: str


class CachedModelEntry(BaseModel):
    model: str
    device: str


class ModelsStatusResponse(BaseModel):
    cached: list[CachedModelEntry]
    cache_size: int
    max_size: int


class UploadResponse(BaseModel):
    file_id: str
    filename: str
    width: int
    height: int
    preview: str = Field(..., description="data:image/png;base64,... preview image")
    path: str


class InferResponse(BaseModel):
    original: str = Field(..., description="data:image/png;base64,... original image (possibly resized)")
    saliency: str = Field(..., description="data:image/png;base64,... saliency overlay result")
    width: int
    height: int

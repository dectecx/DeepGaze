"""
Response schemas (Pydantic v2)
"""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class ErrorResponse(BaseModel):
    error: str = Field(..., description="Human-readable error message")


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


class InferResponse(BaseModel):
    original: str = Field(..., description="data:image/png;base64,... original image (possibly resized)")
    saliency: str = Field(..., description="data:image/png;base64,... saliency overlay result")
    saliency_raw: Optional[str] = Field(None, description="Pure jet colormap saliency; present when include_raw_saliency=true")
    width: int
    height: int


class BatchInferResultItem(BaseModel):
    file_id: str
    status: str = Field(..., description="'ok' or 'error'")
    error: Optional[str] = None
    original: Optional[str] = Field(None, description="Present when status is ok")
    saliency: Optional[str] = Field(None, description="Present when status is ok")
    saliency_raw: Optional[str] = Field(None, description="Pure saliency map when include_raw_saliency=true")
    width: Optional[int] = None
    height: Optional[int] = None


class BatchInferResponse(BaseModel):
    results: list[BatchInferResultItem]
    completed: int = Field(..., description="Number of successfully processed images")
    failed: int = Field(..., description="Number of failed or missing images")
    total: int


class UploadsStatusResponse(BaseModel):
    file_count: int
    total_bytes: int
    max_total_mb: int
    max_file_mb: int
    batch_max_files: int
    usage_percent: float = Field(..., description="Percentage of max total storage used")
    upload_ttl_hours: float = Field(..., description="Background cleanup removes files older than this")
    upload_cleanup_interval_seconds: int = Field(
        ...,
        description="How often the server runs automatic upload cleanup",
    )


class CleanupResponse(BaseModel):
    deleted_count: int
    freed_bytes: int
    remaining_count: int
    remaining_bytes: int


class DeleteUploadResponse(BaseModel):
    deleted: bool = True
    file_id: str


class StatsResponse(BaseModel):
    online: int = Field(..., description="Clients currently connected via WebSocket")
    total_visits: int = Field(..., description="Cumulative page visits (deduplicated client-side)")
    total_analyses: int = Field(..., description="Cumulative images analyzed (single + batch)")

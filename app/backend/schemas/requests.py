"""
Request schemas (Pydantic v2)
"""
from __future__ import annotations

from typing import Annotated, Literal, Optional

from pydantic import BaseModel, Field, StringConstraints

# Uploaded file ids are server-generated UUID4 strings; constraining the shape
# here blocks glob wildcards / path traversal before any filesystem lookup.
_UUID_PATTERN = r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
FileId = Annotated[str, StringConstraints(pattern=_UUID_PATTERN)]


class FixationPoint(BaseModel):
    x: float = Field(..., description="Fixation X coordinate (pixels, original image size)")
    y: float = Field(..., description="Fixation Y coordinate (pixels, original image size)")


class InferParamsBase(BaseModel):
    """Shared inference parameters for single and batch requests."""
    model: Literal["I", "IIE", "III", "MSDB"] = Field("IIE", description="DeepGaze model version")
    device: Literal["cpu", "cuda"] = Field("cpu", description="Inference device")
    resize: Optional[int] = Field(None, ge=64, le=4096, description="Max longer-side pixels; None means no resize")
    pixel_per_dva: float = Field(35.0, gt=0, description="Pixels per degree of visual angle (required for MSDB)")
    fixations: list[FixationPoint] = Field(default_factory=list, description="Fixation history (used by III model)")
    overlay_alpha: float = Field(0.5, ge=0.0, le=1.0, description="Saliency overlay opacity (0 = original only, 1 = full saliency)")
    include_raw_saliency: bool = Field(False, description="Also return pure jet colormap saliency (no overlay)")


class InferRequest(InferParamsBase):
    file_id: FileId = Field(..., description="file_id (UUID) returned by upload endpoint")


class BatchInferRequest(InferParamsBase):
    file_ids: list[FileId] = Field(..., min_length=1, description="file_ids (UUIDs) returned by upload endpoint")


class CleanupRequest(BaseModel):
    max_age_minutes: float = Field(
        ...,
        ge=0,
        description="Delete files older than this many minutes; 0 deletes all uploads",
    )

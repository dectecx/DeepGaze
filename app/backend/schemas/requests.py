"""
Request schemas (Pydantic v2)
"""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


class FixationPoint(BaseModel):
    x: float = Field(..., description="Fixation X coordinate (pixels, original image size)")
    y: float = Field(..., description="Fixation Y coordinate (pixels, original image size)")


class InferRequest(BaseModel):
    file_id: str = Field(..., description="file_id returned by upload endpoint")
    model: Literal["I", "IIE", "III", "MSDB"] = Field("IIE", description="DeepGaze model version")
    device: Literal["cpu", "cuda"] = Field("cpu", description="Inference device")
    resize: Optional[int] = Field(None, ge=64, le=4096, description="Max longer-side pixels; None means no resize")
    pixel_per_dva: float = Field(35.0, gt=0, description="Pixels per degree of visual angle (required for MSDB)")
    fixations: list[FixationPoint] = Field(default_factory=list, description="Fixation history (used by III model)")
    overlay_alpha: float = Field(0.5, ge=0.0, le=1.0, description="Saliency overlay opacity (0 = original only, 1 = full saliency)")
    include_raw_saliency: bool = Field(False, description="Also return pure jet colormap saliency (no overlay)")


class BatchInferRequest(BaseModel):
    file_ids: list[str] = Field(..., min_length=1, description="file_ids returned by upload endpoint")
    model: Literal["I", "IIE", "III", "MSDB"] = Field("IIE", description="DeepGaze model version")
    device: Literal["cpu", "cuda"] = Field("cpu", description="Inference device")
    resize: Optional[int] = Field(None, ge=64, le=4096, description="Max longer-side pixels; None means no resize")
    pixel_per_dva: float = Field(35.0, gt=0, description="Pixels per degree of visual angle (required for MSDB)")
    fixations: list[FixationPoint] = Field(default_factory=list, description="Fixation history (used by III model)")
    overlay_alpha: float = Field(0.5, ge=0.0, le=1.0, description="Saliency overlay opacity (0 = original only, 1 = full saliency)")
    include_raw_saliency: bool = Field(False, description="Also return pure jet colormap saliency (no overlay)")


class CleanupRequest(BaseModel):
    max_age_minutes: float = Field(
        ...,
        ge=0,
        description="Delete files older than this many minutes; 0 deletes all uploads",
    )

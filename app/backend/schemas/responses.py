"""
回應 Schema（Pydantic v2）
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


class UploadResponse(BaseModel):
    file_id: str
    filename: str
    width: int
    height: int
    preview: str = Field(..., description="data:image/png;base64,... 預覽圖")
    path: str


class InferResponse(BaseModel):
    original: str = Field(..., description="data:image/png;base64,... 原圖（可能已縮放）")
    saliency: str = Field(..., description="data:image/png;base64,... 眼動預測圖疊加結果")
    width: int
    height: int

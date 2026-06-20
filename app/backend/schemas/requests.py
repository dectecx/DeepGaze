"""
請求 Schema（Pydantic v2）
"""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


class FixationPoint(BaseModel):
    x: float = Field(..., description="注視點 X 座標（像素，原始圖片尺寸）")
    y: float = Field(..., description="注視點 Y 座標（像素，原始圖片尺寸）")


class InferRequest(BaseModel):
    file_id: str = Field(..., description="upload 端點回傳的 file_id")
    model: Literal["I", "IIE", "III", "MSDB"] = Field("IIE", description="DeepGaze 模型版本")
    device: Literal["cpu", "cuda"] = Field("cpu", description="推論裝置")
    resize: Optional[int] = Field(None, ge=64, le=4096, description="長邊最大像素；None 表示不縮放")
    pixel_per_dva: float = Field(35.0, gt=0, description="每視角度像素數（MSDB 必填）")
    fixations: list[FixationPoint] = Field(default_factory=list, description="眼動歷史（III 模型使用）")

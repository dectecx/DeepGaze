"""
圖片服務
處理上傳、縮放、centerbias 準備、眼動預測圖合成等圖片相關邏輯。
"""
from __future__ import annotations

import base64
import io
import uuid
from pathlib import Path
from typing import Optional

import numpy as np
from PIL import Image

from app.backend.core.config import settings
from app.backend.services.inference_utils import (
    density_to_png_b64,
    image_to_png_b64,
    load_image,
    maybe_resize,
    prepare_centerbias,
    run_model,
)


def save_upload(content: bytes, original_filename: str) -> tuple[str, Path]:
    """儲存上傳檔案，回傳 (file_id, dest_path)"""
    file_id = str(uuid.uuid4())
    ext = Path(original_filename).suffix.lower() or ".png"
    dest = settings.upload_dir / f"{file_id}{ext}"
    dest.write_bytes(content)
    return file_id, dest


def make_preview(content: bytes) -> tuple[np.ndarray, str]:
    """從檔案 bytes 產生預覽 base64，回傳 (image_array, preview_data_uri)"""
    image = np.array(Image.open(io.BytesIO(content)).convert("RGB"))
    return image, image_to_png_b64(image)


def run_inference_sync(
    image_path: Path,
    model_name: str,
    device: str,
    resize: Optional[int],
    pixel_per_dva: float,
    fixations: list[dict],
    cached_model=None,
) -> dict:
    """
    同步執行推論（應在 asyncio.to_thread 中呼叫）。
    若 cached_model 為 None 則每次重新載入（相容舊行為）。
    """
    image = load_image(image_path)
    h0, w0 = image.shape[:2]
    print(f"[圖片] 原始大小：{w0}×{h0}")

    image = maybe_resize(image, resize)
    h, w = image.shape[:2]
    if resize and (h, w) != (h0, w0):
        print(f"[圖片] 縮放後：{w}×{h}")

    centerbias = prepare_centerbias(image, settings.root_dir)
    print(f"[推論] 模型：DeepGaze{model_name}，裝置：{device}")

    if cached_model is not None:
        import torch
        import deepgaze_pytorch

        img_t_fn = __import__("app.backend.services.inference_utils", fromlist=["image_to_tensor"]).image_to_tensor
        cb_t_fn  = __import__("app.backend.services.inference_utils", fromlist=["centerbias_to_tensor"]).centerbias_to_tensor
        img_t = img_t_fn(image, device)
        cb_t  = cb_t_fn(centerbias, device)

        with torch.no_grad():
            if model_name in ("I", "IIE"):
                log_density = cached_model(img_t, cb_t).squeeze().cpu().numpy()
            elif model_name == "III":
                if fixations:
                    fx = np.array([f["x"] for f in fixations], dtype=np.float32)
                    fy = np.array([f["y"] for f in fixations], dtype=np.float32)
                else:
                    print("[提示] 未提供眼動歷史，使用圖片中央作為起始點")
                    fx = np.array([w / 2], dtype=np.float32)
                    fy = np.array([h / 2], dtype=np.float32)
                import torch as _t
                x_hist = _t.tensor([fx[cached_model.included_fixations]], dtype=_t.float32).to(device)
                y_hist = _t.tensor([fy[cached_model.included_fixations]], dtype=_t.float32).to(device)
                log_density = cached_model(img_t, cb_t, x_hist, y_hist).squeeze().cpu().numpy()
            elif model_name == "MSDB":
                log_density = cached_model(img_t, cb_t, pixel_per_dva=pixel_per_dva, dataset=None).squeeze().cpu().numpy()
            else:
                raise ValueError(f"未知模型：{model_name}")
    else:
        log_density = run_model(model_name, device, image, centerbias, fixations, pixel_per_dva)

    print("[完成] 推論完成，產生眼動預測圖中...")
    return {
        "original": image_to_png_b64(image),
        "saliency": density_to_png_b64(image, log_density),
        "width": w,
        "height": h,
    }

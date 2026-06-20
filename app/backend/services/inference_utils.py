"""
共用推論工具
抽取自 main.py / predict.py / predict_batch.py 的重複邏輯。
deepgaze_pytorch/ 目錄維持純淨，所有 web 層的輔助函式集中於此。
"""
from __future__ import annotations

import asyncio
import base64
import io
import sys
from pathlib import Path
from typing import Any, Optional

import numpy as np
from PIL import Image
from scipy.ndimage import zoom
from scipy.special import logsumexp

ROOT = Path(__file__).parent.parent.parent.parent  # DeepGaze/


# ── 圖片載入 ──────────────────────────────────────────────

def load_image(path: str | Path) -> np.ndarray:
    """載入圖片為 RGB numpy array (H, W, 3)"""
    return np.array(Image.open(path).convert("RGB"))


def maybe_resize(image: np.ndarray, max_side: Optional[int]) -> np.ndarray:
    """長邊超過 max_side 時等比例縮放"""
    if max_side is None:
        return image
    h, w = image.shape[:2]
    longer = max(h, w)
    if longer <= max_side:
        return image
    scale = max_side / longer
    return np.array(Image.fromarray(image).resize((int(w * scale), int(h * scale)), Image.LANCZOS))


# ── Centerbias ────────────────────────────────────────────

def prepare_centerbias(image: np.ndarray, root: Path = ROOT) -> np.ndarray:
    """載入並縮放 centerbias；若檔案不存在則回傳零偏差"""
    h, w = image.shape[:2]
    centerbias_path = root / "centerbias_mit1003.npy"
    if centerbias_path.is_file():
        template = np.load(str(centerbias_path)).astype(np.float64)
        cb = zoom(template, (h / template.shape[0], w / template.shape[1]), order=0, mode="nearest")
    else:
        cb = np.zeros((h, w), dtype=np.float64)
    cb -= logsumexp(cb)
    return cb


# ── Tensor 轉換 ───────────────────────────────────────────

def image_to_tensor(image: np.ndarray, device: str):
    import torch
    arr = image.transpose(2, 0, 1).astype(np.float32)
    return torch.from_numpy(arr[np.newaxis]).to(device)


def centerbias_to_tensor(cb: np.ndarray, device: str):
    import torch
    return torch.from_numpy(cb[np.newaxis].astype(np.float32)).to(device)


# ── 模型 dispatch ─────────────────────────────────────────

def run_model(
    model_name: str,
    device: str,
    image: np.ndarray,
    centerbias: np.ndarray,
    fixations: list[dict[str, Any]] | None = None,
    pixel_per_dva: float = 35.0,
) -> np.ndarray:
    """
    執行 DeepGaze 推論，回傳 log_density numpy array。
    支援：I / IIE / III / MSDB
    """
    import torch
    import deepgaze_pytorch

    img_t = image_to_tensor(image, device)
    cb_t = centerbias_to_tensor(centerbias, device)
    h, w = image.shape[:2]

    with torch.no_grad():
        if model_name == "I":
            model = deepgaze_pytorch.DeepGazeI(pretrained=True).eval().to(device)
            log_density = model(img_t, cb_t).squeeze().cpu().numpy()

        elif model_name == "IIE":
            model = deepgaze_pytorch.DeepGazeIIE(pretrained=True).eval().to(device)
            log_density = model(img_t, cb_t).squeeze().cpu().numpy()

        elif model_name == "III":
            model = deepgaze_pytorch.DeepGazeIII(pretrained=True).eval().to(device)
            if fixations:
                fx = np.array([f["x"] for f in fixations], dtype=np.float32)
                fy = np.array([f["y"] for f in fixations], dtype=np.float32)
            else:
                print("[提示] 未提供眼動歷史，使用圖片中央作為起始點")
                fx = np.array([w / 2], dtype=np.float32)
                fy = np.array([h / 2], dtype=np.float32)
            x_hist = torch.tensor([fx[model.included_fixations]], dtype=torch.float32).to(device)
            y_hist = torch.tensor([fy[model.included_fixations]], dtype=torch.float32).to(device)
            log_density = model(img_t, cb_t, x_hist, y_hist).squeeze().cpu().numpy()

        elif model_name == "MSDB":
            model = deepgaze_pytorch.DeepGazeMSDB(pretrained=True).eval().to(device)
            log_density = model(img_t, cb_t, pixel_per_dva=pixel_per_dva, dataset=None).squeeze().cpu().numpy()

        else:
            raise ValueError(f"未知模型：{model_name}（支援：I / IIE / III / MSDB）")

    return log_density


# ── 視覺化 ────────────────────────────────────────────────

def density_to_png_bytes(image: np.ndarray, log_density: np.ndarray) -> bytes:
    """將眼動預測圖疊加在原圖上，回傳 PNG bytes"""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    saliency = np.exp(log_density)
    saliency = (saliency - saliency.min()) / (saliency.max() - saliency.min() + 1e-8)

    fig, ax = plt.subplots(figsize=(image.shape[1] / 100, image.shape[0] / 100), dpi=100)
    ax.imshow(image)
    ax.imshow(saliency, cmap="jet", alpha=0.5, vmin=0, vmax=1)
    ax.axis("off")
    plt.tight_layout(pad=0)

    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", pad_inches=0, dpi=100)
    plt.close(fig)
    buf.seek(0)
    return buf.read()


def image_to_png_b64(image: np.ndarray) -> str:
    """numpy RGB array → base64 PNG data URI"""
    buf = io.BytesIO()
    Image.fromarray(image).save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def density_to_png_b64(image: np.ndarray, log_density: np.ndarray) -> str:
    """眼動預測圖疊加原圖 → base64 PNG data URI"""
    raw = density_to_png_bytes(image, log_density)
    return "data:image/png;base64," + base64.b64encode(raw).decode()

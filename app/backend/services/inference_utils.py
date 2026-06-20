"""
Shared inference utilities.
Extracted from duplicated logic in main.py / predict.py / predict_batch.py.
Keep deepgaze_pytorch/ pristine; all web-layer helpers live here.
"""
from __future__ import annotations

import base64
import io
import logging
from pathlib import Path
from typing import Any, Optional

import numpy as np
from PIL import Image
from scipy.ndimage import zoom
from scipy.special import logsumexp

ROOT = Path(__file__).parent.parent.parent.parent  # DeepGaze/

logger = logging.getLogger("dg.inference")


# ── Image loading ──────────────────────────────────────────────

def load_image(path: str | Path) -> np.ndarray:
    """Load image as RGB numpy array (H, W, 3)"""
    return np.array(Image.open(path).convert("RGB"))


def maybe_resize(image: np.ndarray, max_side: Optional[int]) -> np.ndarray:
    """Scale proportionally when the longer side exceeds max_side"""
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
    """Load and resize centerbias; return zero bias if file is missing"""
    h, w = image.shape[:2]
    centerbias_path = root / "centerbias_mit1003.npy"
    if centerbias_path.is_file():
        template = np.load(str(centerbias_path)).astype(np.float64)
        cb = zoom(template, (h / template.shape[0], w / template.shape[1]), order=0, mode="nearest")
    else:
        cb = np.zeros((h, w), dtype=np.float64)
    cb -= logsumexp(cb)
    return cb


# ── Tensor conversion ───────────────────────────────────────────

def image_to_tensor(image: np.ndarray, device: str):
    import torch
    arr = image.transpose(2, 0, 1).astype(np.float32)
    return torch.from_numpy(arr[np.newaxis]).to(device)


def centerbias_to_tensor(cb: np.ndarray, device: str):
    import torch
    return torch.from_numpy(cb[np.newaxis].astype(np.float32)).to(device)


# ── Model dispatch ─────────────────────────────────────────

def run_model(
    model_name: str,
    device: str,
    image: np.ndarray,
    centerbias: np.ndarray,
    fixations: list[dict[str, Any]] | None = None,
    pixel_per_dva: float = 35.0,
    cached_model=None,
) -> np.ndarray:
    """
    Run DeepGaze inference; return log_density numpy array.
    If cached_model is provided, use it directly (no download / instantiation).
    Supports: I / IIE / III / MSDB
    """
    import torch

    img_t = image_to_tensor(image, device)
    cb_t = centerbias_to_tensor(centerbias, device)
    h, w = image.shape[:2]

    def _load(cls):
        return cls(pretrained=True).eval().to(device)

    with torch.no_grad():
        if model_name in ("I", "IIE"):
            if cached_model is None:
                import deepgaze_pytorch
                model = _load(deepgaze_pytorch.DeepGazeI if model_name == "I" else deepgaze_pytorch.DeepGazeIIE)
            else:
                model = cached_model
            log_density = model(img_t, cb_t).squeeze().cpu().numpy()

        elif model_name == "III":
            if cached_model is None:
                import deepgaze_pytorch
                model = _load(deepgaze_pytorch.DeepGazeIII)
            else:
                model = cached_model
            if fixations:
                fx = np.array([f["x"] for f in fixations], dtype=np.float32)
                fy = np.array([f["y"] for f in fixations], dtype=np.float32)
            else:
                logger.info("[Note] No fixation history provided; using image center as starting point")
                fx = np.array([w / 2], dtype=np.float32)
                fy = np.array([h / 2], dtype=np.float32)
            x_hist = torch.tensor([fx[model.included_fixations]], dtype=torch.float32).to(device)
            y_hist = torch.tensor([fy[model.included_fixations]], dtype=torch.float32).to(device)
            log_density = model(img_t, cb_t, x_hist, y_hist).squeeze().cpu().numpy()

        elif model_name == "MSDB":
            if cached_model is None:
                import deepgaze_pytorch
                model = _load(deepgaze_pytorch.DeepGazeMSDB)
            else:
                model = cached_model
            log_density = model(img_t, cb_t, pixel_per_dva=pixel_per_dva, dataset=None).squeeze().cpu().numpy()

        else:
            raise ValueError(f"Unknown model: {model_name} (supported: I / IIE / III / MSDB)")

    return log_density


# ── Visualization ────────────────────────────────────────────────

def density_to_png_bytes(image: np.ndarray, log_density: np.ndarray, alpha: float = 0.5) -> bytes:
    """Overlay saliency map on original image and return PNG bytes"""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    saliency = np.exp(log_density)
    saliency = (saliency - saliency.min()) / (saliency.max() - saliency.min() + 1e-8)

    fig, ax = plt.subplots(figsize=(image.shape[1] / 100, image.shape[0] / 100), dpi=100)
    ax.imshow(image)
    ax.imshow(saliency, cmap="jet", alpha=alpha, vmin=0, vmax=1)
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


def density_to_png_b64(image: np.ndarray, log_density: np.ndarray, alpha: float = 0.5) -> str:
    """Saliency overlay on original image → base64 PNG data URI"""
    raw = density_to_png_bytes(image, log_density, alpha=alpha)
    return "data:image/png;base64," + base64.b64encode(raw).decode()


def _normalize_saliency(log_density: np.ndarray) -> np.ndarray:
    saliency = np.exp(log_density)
    return (saliency - saliency.min()) / (saliency.max() - saliency.min() + 1e-8)


def density_to_raw_png_bytes(log_density: np.ndarray) -> bytes:
    """Pure jet colormap saliency map (no original image overlay) → PNG bytes"""
    import matplotlib.cm as cm

    norm = _normalize_saliency(log_density)
    rgb = (cm.jet(norm)[..., :3] * 255).astype(np.uint8)
    buf = io.BytesIO()
    Image.fromarray(rgb).save(buf, format="PNG")
    return buf.getvalue()


def density_to_raw_png_b64(log_density: np.ndarray) -> str:
    """Pure jet colormap saliency map → base64 PNG data URI"""
    raw = density_to_raw_png_bytes(log_density)
    return "data:image/png;base64," + base64.b64encode(raw).decode()

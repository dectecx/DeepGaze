"""
Shared inference utilities.
Extracted from duplicated logic in main.py / predict.py / predict_batch.py.
Keep deepgaze_pytorch/ pristine; all web-layer helpers live here.
"""
from __future__ import annotations

import base64
import functools
import io
import logging
from pathlib import Path
from typing import Any, Optional

import numpy as np
from PIL import Image
from scipy.ndimage import zoom
from scipy.special import logsumexp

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

@functools.lru_cache(maxsize=4)
def _load_centerbias_template(path_str: str) -> np.ndarray:
    """Load and cache the centerbias template array (keyed by path).

    Only successful loads are cached, so a file added after startup is still
    picked up. The returned array is read-only and must not be mutated.
    """
    template = np.load(path_str).astype(np.float64)
    template.setflags(write=False)
    return template


def prepare_centerbias(image: np.ndarray, centerbias_path: Path) -> np.ndarray:
    """Resize the (cached) centerbias template to the image; zero bias if missing."""
    h, w = image.shape[:2]
    path = Path(centerbias_path)
    if path.is_file():
        template = _load_centerbias_template(str(path))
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


# ── Device ─────────────────────────────────────────────────

def cuda_available() -> bool:
    """Return True if a usable CUDA device is present on this machine."""
    import torch
    return torch.cuda.is_available()


# ── Scanpath history (DeepGaze III) ─────────────────────────

def _select_fixation_history(
    fx: np.ndarray,
    fy: np.ndarray,
    included_fixations: list[int],
) -> tuple[np.ndarray, np.ndarray]:
    """Pick the historical fixations DeepGaze III needs, padding missing ones with NaN.

    DeepGaze III's ``included_fixations`` is a list of negative offsets
    (e.g. ``[-1, -2, -3, -4]``). Indexing ``fx[included_fixations]`` directly
    raises "index out of bounds" when the scanpath is shorter than required
    (too few / no coordinates). Instead we mirror upstream's
    ``allow_missing_fixations`` behaviour: positions older than the available
    history are filled with NaN, which the scanpath network deactivates via
    ``torch.isnan`` (see ``FlexibleScanpathHistoryEncoding``).
    """
    n = len(fx)
    hist_x: list[float] = []
    hist_y: list[float] = []
    for idx in included_fixations:
        if idx < -n:
            hist_x.append(np.nan)
            hist_y.append(np.nan)
        else:
            hist_x.append(float(fx[idx]))
            hist_y.append(float(fy[idx]))
    return (
        np.array(hist_x, dtype=np.float32),
        np.array(hist_y, dtype=np.float32),
    )


# ── Model dispatch ─────────────────────────────────────────

def run_model(
    model_name: str,
    device: str,
    image: np.ndarray,
    centerbias: np.ndarray,
    cached_model,
    fixations: list[dict[str, Any]] | None = None,
    pixel_per_dva: float = 35.0,
) -> np.ndarray:
    """
    Run DeepGaze inference on a cached model; return log_density numpy array.

    ``cached_model`` is required and must come from ``model_cache``; model
    instantiation lives there, so this function never downloads or builds models.
    Supports: I / IIE / III / MSDB
    """
    import torch

    img_t = image_to_tensor(image, device)
    cb_t = centerbias_to_tensor(centerbias, device)
    h, w = image.shape[:2]
    model = cached_model

    with torch.no_grad():
        if model_name in ("I", "IIE"):
            log_density = model(img_t, cb_t).squeeze().cpu().numpy()

        elif model_name == "III":
            if fixations:
                fx = np.array([f["x"] for f in fixations], dtype=np.float32)
                fy = np.array([f["y"] for f in fixations], dtype=np.float32)
            else:
                logger.info("[Note] No fixation history provided; using image center as starting point")
                fx = np.array([w / 2], dtype=np.float32)
                fy = np.array([h / 2], dtype=np.float32)
            hist_x, hist_y = _select_fixation_history(fx, fy, model.included_fixations)
            x_hist = torch.tensor([hist_x], dtype=torch.float32).to(device)
            y_hist = torch.tensor([hist_y], dtype=torch.float32).to(device)
            log_density = model(img_t, cb_t, x_hist, y_hist).squeeze().cpu().numpy()

        elif model_name == "MSDB":
            log_density = model(img_t, cb_t, pixel_per_dva=pixel_per_dva, dataset=None).squeeze().cpu().numpy()

        else:
            raise ValueError(f"Unknown model: {model_name} (supported: I / IIE / III / MSDB)")

    return log_density


# ── Visualization ────────────────────────────────────────────────

def density_to_png_bytes(image: np.ndarray, log_density: np.ndarray, alpha: float = 0.5) -> bytes:
    """Alpha-blend a jet-colormap saliency map over the original image → PNG bytes.

    Uses numpy/PIL (no matplotlib figure): output dimensions exactly match the
    input image, so they stay consistent with the width/height returned by the API.
    """
    import matplotlib.cm as cm

    norm = _normalize_saliency(log_density)
    h, w = image.shape[:2]
    if norm.shape != (h, w):
        # Safety net: model output should already match, but resize if it ever differs
        norm = (
            np.asarray(Image.fromarray((norm * 255).astype(np.uint8)).resize((w, h), Image.BILINEAR))
            .astype(np.float64)
            / 255.0
        )

    jet_rgb = cm.jet(norm)[..., :3]  # (H, W, 3) in [0, 1]
    base = image.astype(np.float64) / 255.0
    blended = (1.0 - alpha) * base + alpha * jet_rgb
    out = (blended * 255.0).clip(0, 255).astype(np.uint8)

    buf = io.BytesIO()
    Image.fromarray(out).save(buf, format="PNG")
    return buf.getvalue()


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

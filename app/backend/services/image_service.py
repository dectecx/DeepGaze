"""
Image service.
Handles upload, resize, centerbias preparation, saliency composition, and related image logic.
"""
from __future__ import annotations

import base64
import io
import uuid
from pathlib import Path
from typing import Callable, Optional

import numpy as np
from PIL import Image

from app.backend.core.config import settings
from app.backend.services.inference_utils import (
    density_to_png_b64,
    density_to_raw_png_b64,
    image_to_png_b64,
    load_image,
    maybe_resize,
    prepare_centerbias,
    run_model,
)


def save_upload(content: bytes, original_filename: str) -> tuple[str, Path]:
    """Save uploaded file; return (file_id, dest_path)"""
    file_id = str(uuid.uuid4())
    ext = Path(original_filename).suffix.lower() or ".png"
    dest = settings.upload_dir / f"{file_id}{ext}"
    dest.write_bytes(content)
    return file_id, dest


def make_preview(content: bytes) -> tuple[np.ndarray, str]:
    """Generate preview base64 from file bytes; return (image_array, preview_data_uri)"""
    image = np.array(Image.open(io.BytesIO(content)).convert("RGB"))
    return image, image_to_png_b64(image)


def resolve_upload_path(file_id: str) -> Path | None:
    """Resolve uploaded image path from file_id; return None if not found."""
    matches = list(settings.upload_dir.glob(f"{file_id}.*"))
    return matches[0] if matches else None


def run_inference_sync(
    image_path: Path,
    model_name: str,
    device: str,
    resize: Optional[int],
    pixel_per_dva: float,
    fixations: list[dict],
    cached_model=None,
    overlay_alpha: float = 0.5,
    include_raw_saliency: bool = False,
) -> dict:
    """
    Run inference synchronously (call inside asyncio.to_thread).
    If cached_model is None, reload model on each call (legacy behavior).
    """
    image = load_image(image_path)
    h0, w0 = image.shape[:2]
    print(f"[Image] Original size: {w0}×{h0}")

    image = maybe_resize(image, resize)
    h, w = image.shape[:2]
    if resize and (h, w) != (h0, w0):
        print(f"[Image] Resized to: {w}×{h}")

    centerbias = prepare_centerbias(image, settings.root_dir)
    print(f"[Inference] Model: DeepGaze{model_name}, device: {device}")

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
                    print("[Note] No fixation history provided; using image center as starting point")
                    fx = np.array([w / 2], dtype=np.float32)
                    fy = np.array([h / 2], dtype=np.float32)
                import torch as _t
                x_hist = _t.tensor([fx[cached_model.included_fixations]], dtype=_t.float32).to(device)
                y_hist = _t.tensor([fy[cached_model.included_fixations]], dtype=_t.float32).to(device)
                log_density = cached_model(img_t, cb_t, x_hist, y_hist).squeeze().cpu().numpy()
            elif model_name == "MSDB":
                log_density = cached_model(img_t, cb_t, pixel_per_dva=pixel_per_dva, dataset=None).squeeze().cpu().numpy()
            else:
                raise ValueError(f"Unknown model: {model_name}")
    else:
        log_density = run_model(model_name, device, image, centerbias, fixations, pixel_per_dva)

    print("[Done] Inference complete; generating saliency map...")
    result = {
        "original": image_to_png_b64(image),
        "saliency": density_to_png_b64(image, log_density, alpha=overlay_alpha),
        "width": w,
        "height": h,
    }
    if include_raw_saliency:
        result["saliency_raw"] = density_to_raw_png_b64(log_density)
    return result


ProgressCallback = Callable[[int, int, str, str, Optional[str]], None]


def run_batch_inference_sync(
    file_ids: list[str],
    model_name: str,
    device: str,
    resize: Optional[int],
    pixel_per_dva: float,
    fixations: list[dict],
    cached_model=None,
    overlay_alpha: float = 0.5,
    include_raw_saliency: bool = False,
    progress_cb: ProgressCallback | None = None,
) -> list[dict]:
    """Run inference sequentially for multiple file_ids (call inside asyncio.to_thread)."""
    total = len(file_ids)
    print(f"[Batch] Processing {total} image(s)...")
    results: list[dict] = []

    for i, file_id in enumerate(file_ids, 1):
        path = resolve_upload_path(file_id)
        label = path.name if path else file_id
        print(f"[Batch {i}/{total}] Processing: {label}")

        if progress_cb:
            progress_cb(i, total, file_id, "running", None)

        if path is None:
            err = "Image not found; please upload again"
            print(f"  [Skip] {file_id}: {err}")
            if progress_cb:
                progress_cb(i, total, file_id, "error", err)
            results.append({"file_id": file_id, "status": "error", "error": err})
            continue

        try:
            item = run_inference_sync(
                image_path=path,
                model_name=model_name,
                device=device,
                resize=resize,
                pixel_per_dva=pixel_per_dva,
                fixations=fixations,
                cached_model=cached_model,
                overlay_alpha=overlay_alpha,
                include_raw_saliency=include_raw_saliency,
            )
            if progress_cb:
                progress_cb(i, total, file_id, "done", None)
            results.append({"file_id": file_id, "status": "ok", **item})
        except Exception as e:
            err = str(e)
            print(f"  [Skip] {label}: {err}")
            if progress_cb:
                progress_cb(i, total, file_id, "error", err)
            results.append({"file_id": file_id, "status": "error", "error": err})

    ok = sum(1 for r in results if r["status"] == "ok")
    print(f"[Batch Done] {ok}/{total} succeeded")
    return results

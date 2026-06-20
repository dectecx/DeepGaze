"""
Image service.
Handles upload, resize, centerbias preparation, saliency composition, and related image logic.
"""
from __future__ import annotations

import io
import logging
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

logger = logging.getLogger("dg.inference")


# Allowed stored extensions, keyed by the format PIL detects from the bytes.
# Decouples the on-disk name from the (untrusted) original filename.
_FORMAT_TO_EXT = {
    "JPEG": ".jpg",
    "PNG": ".png",
    "WEBP": ".webp",
    "BMP": ".bmp",
    "GIF": ".gif",
    "TIFF": ".tiff",
}


def _detect_extension(content: bytes) -> str:
    """Pick a safe extension from the image's real format (header only)."""
    try:
        with Image.open(io.BytesIO(content)) as img:
            return _FORMAT_TO_EXT.get(img.format or "", ".png")
    except Exception:
        return ".png"


def save_upload(content: bytes) -> tuple[str, Path]:
    """Save uploaded file under a UUID name with an extension derived from the
    actual image format (not the client-supplied filename); return (file_id, dest)."""
    file_id = str(uuid.uuid4())
    ext = _detect_extension(content)
    dest = settings.upload_dir / f"{file_id}{ext}"
    dest.write_bytes(content)
    return file_id, dest


def make_preview(content: bytes) -> tuple[np.ndarray, str]:
    """Generate preview base64 from file bytes; return (image_array, preview_data_uri)"""
    image = np.array(Image.open(io.BytesIO(content)).convert("RGB"))
    return image, image_to_png_b64(image)


def resolve_upload_path(file_id: str) -> Path | None:
    """Resolve uploaded image path from file_id; return None if not found.

    Defense in depth: only return a match that resolves to a regular file
    directly inside the upload directory, so a crafted file_id cannot escape it.
    """
    upload_dir = settings.upload_dir.resolve()
    for match in upload_dir.glob(f"{file_id}.*"):
        resolved = match.resolve()
        if resolved.parent == upload_dir and resolved.is_file():
            return resolved
    return None


def delete_upload_file(file_id: str) -> bool:
    """Delete one uploaded image by file_id. Returns False if not found."""
    path = resolve_upload_path(file_id)
    if path is None:
        return False
    path.unlink(missing_ok=True)
    return True


def run_inference_sync(
    image_path: Path,
    model_name: str,
    device: str,
    resize: Optional[int],
    pixel_per_dva: float,
    fixations: list[dict],
    cached_model,
    overlay_alpha: float = 0.5,
    include_raw_saliency: bool = False,
) -> dict:
    """Run inference synchronously (call inside asyncio.to_thread)."""
    image = load_image(image_path)
    h0, w0 = image.shape[:2]
    logger.info(f"[Image] Original size: {w0}×{h0}")

    image = maybe_resize(image, resize)
    h, w = image.shape[:2]
    if resize and (h, w) != (h0, w0):
        logger.info(f"[Image] Resized to: {w}×{h}")

    centerbias = prepare_centerbias(image, settings.centerbias_path)
    logger.info(f"[Inference] Model: DeepGaze{model_name}, device: {device}")

    log_density = run_model(model_name, device, image, centerbias, cached_model, fixations, pixel_per_dva)

    logger.info("[Done] Inference complete; generating saliency map...")
    result = {
        "original": image_to_png_b64(image),
        "saliency": density_to_png_b64(image, log_density, alpha=overlay_alpha),
        "width": w,
        "height": h,
    }
    if include_raw_saliency:
        result["saliency_raw"] = density_to_raw_png_b64(log_density)
    return result


ProgressCallback = Callable[[int, int, str, str, Optional[str], Optional[dict]], None]


def run_batch_inference_sync(
    file_ids: list[str],
    model_name: str,
    device: str,
    resize: Optional[int],
    pixel_per_dva: float,
    fixations: list[dict],
    cached_model,
    overlay_alpha: float = 0.5,
    include_raw_saliency: bool = False,
    progress_cb: ProgressCallback | None = None,
) -> list[dict]:
    """Run inference sequentially for multiple file_ids (call inside asyncio.to_thread)."""
    total = len(file_ids)
    logger.info(f"[Batch] Processing {total} image(s)...")
    results: list[dict] = []

    for i, file_id in enumerate(file_ids, 1):
        path = resolve_upload_path(file_id)
        label = path.name if path else file_id
        logger.info(f"[Batch {i}/{total}] Processing: {label}")

        if progress_cb:
            progress_cb(i, total, file_id, "running", None, None)

        if path is None:
            err = "Cancelled"
            logger.info(f"  [Skip] {file_id}: upload removed (cancelled or missing)")
            if progress_cb:
                progress_cb(i, total, file_id, "error", err, None)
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
                progress_cb(i, total, file_id, "done", None, item)
            results.append({"file_id": file_id, "status": "ok", **item})
        except Exception as e:
            err = str(e)
            logger.error(f"  [Skip] {label}: {err}")
            if progress_cb:
                progress_cb(i, total, file_id, "error", err, None)
            results.append({"file_id": file_id, "status": "error", "error": err})

    ok = sum(1 for r in results if r["status"] == "ok")
    logger.info(f"[Batch Done] {ok}/{total} succeeded")
    return results

"""
Inference routes
"""
from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter, Depends, HTTPException

from app.backend.api.deps import get_model_cache
from app.backend.core.config import settings
from app.backend.schemas.requests import BatchInferRequest, InferRequest
from app.backend.schemas.responses import (
    BatchInferResponse,
    BatchInferResultItem,
    ErrorResponse,
    InferResponse,
)
from app.backend.services.image_service import (
    resolve_upload_path,
    run_inference_sync,
    run_single_in_batch_sync,
)
from app.backend.services.inference_utils import cuda_available
from app.backend.services.stats import broadcast_stats
from app.backend.services.stats_store import stats_store
from app.backend.services.upload_cleanup import max_total_bytes, uploads_stats
from app.backend.websocket.manager import manager

logger = logging.getLogger("dg.inference")

router = APIRouter()

_ERROR_RESPONSES = {400: {"model": ErrorResponse}, 404: {"model": ErrorResponse}, 500: {"model": ErrorResponse}}
_BATCH_ERROR_RESPONSES = {400: {"model": ErrorResponse}, 500: {"model": ErrorResponse}, 507: {"model": ErrorResponse}}

_CUDA_UNAVAILABLE_MSG = "CUDA device requested but no GPU is available on this server; retry with device='cpu'."

# Cap concurrent heavy model forwards so parallel requests cannot exhaust RAM/VRAM.
# Bound lazily to the running loop on first use (Python 3.10+).
_inference_semaphore = asyncio.Semaphore(settings.max_concurrent_inferences)


def _require_device(device: str) -> None:
    """Reject a CUDA request early when the server has no usable GPU."""
    if device == "cuda" and not cuda_available():
        raise HTTPException(status_code=400, detail=_CUDA_UNAVAILABLE_MSG)


async def _run_guarded(fn, on_start=None):
    """Run a blocking inference fn in a worker thread under the concurrency cap.

    When all slots are taken the request waits; clients are told it is queued.
    ``on_start`` (optional async callback) runs once the slot is acquired, just
    before the work starts — used to broadcast the per-image "running" state so
    a queued batch image is not reported as running while it is still waiting.
    """
    if _inference_semaphore.locked():
        logger.info("[Queue] Inference at capacity; request queued until a slot frees up")
    async with _inference_semaphore:
        if on_start is not None:
            await on_start()
        return await asyncio.to_thread(fn)


async def _broadcast_batch_progress(
    current: int,
    total: int,
    file_id: str,
    status: str,
    error: str | None = None,
    result: dict | None = None,
) -> None:
    payload: dict = {
        "type": "batch_progress",
        "current": current,
        "total": total,
        "file_id": file_id,
        "status": status,
        "error": error,
    }
    if result is not None and status == "done":
        payload["saliency"] = result.get("saliency")
        payload["original"] = result.get("original")
        payload["width"] = result.get("width")
        payload["height"] = result.get("height")
        if result.get("saliency_raw"):
            payload["saliency_raw"] = result["saliency_raw"]
    await manager.broadcast(payload)


@router.post("/infer", response_model=InferResponse, responses=_ERROR_RESPONSES)
async def infer(
    payload: InferRequest,
    cache=Depends(get_model_cache),
) -> InferResponse:
    """Run DeepGaze inference; broadcast inference logs via WebSocket in real time"""
    _require_device(payload.device)

    image_path = resolve_upload_path(payload.file_id)
    if image_path is None:
        raise HTTPException(status_code=404, detail="Image not found; please upload again")

    fixations_raw = [{"x": f.x, "y": f.y} for f in payload.fixations]

    try:
        def _run():
            cached_model = cache.get(payload.model, payload.device)
            return run_inference_sync(
                image_path=image_path,
                model_name=payload.model,
                device=payload.device,
                resize=payload.resize,
                pixel_per_dva=payload.pixel_per_dva,
                fixations=fixations_raw,
                cached_model=cached_model,
                overlay_alpha=payload.overlay_alpha,
                include_raw_saliency=payload.include_raw_saliency,
            )

        result = await _run_guarded(_run)
        await stats_store.add_analyses(1)
        await broadcast_stats()
        return InferResponse(**result)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[Error] {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/infer/batch", response_model=BatchInferResponse, responses=_BATCH_ERROR_RESPONSES)
async def infer_batch(
    payload: BatchInferRequest,
    cache=Depends(get_model_cache),
) -> BatchInferResponse:
    """Run DeepGaze inference on multiple images sequentially; progress via WebSocket"""
    _require_device(payload.device)

    if len(payload.file_ids) > settings.batch_max_files:
        raise HTTPException(status_code=400, detail=f"At most {settings.batch_max_files} images per batch")

    _, upload_bytes = uploads_stats()
    if upload_bytes > max_total_bytes():
        raise HTTPException(
            status_code=507,
            detail=(
                f"Upload storage exceeds {settings.upload_max_total_mb} MB limit. "
                "Run cleanup before batch inference."
            ),
        )

    fixations_raw = [{"x": f.x, "y": f.y} for f in payload.fixations]
    total = len(payload.file_ids)

    try:
        # Fetch (and hold a reference to) the model once so the LRU cache cannot
        # evict it mid-batch; cache.get is blocking so run it off the event loop.
        cached_model = await asyncio.to_thread(cache.get, payload.model, payload.device)
        logger.info(f"[Batch] Processing {total} image(s)...")

        raw: list[dict] = []
        for i, file_id in enumerate(payload.file_ids, 1):
            def _run(fid: str = file_id, idx: int = i) -> dict:
                return run_single_in_batch_sync(
                    file_id=fid,
                    model_name=payload.model,
                    device=payload.device,
                    resize=payload.resize,
                    pixel_per_dva=payload.pixel_per_dva,
                    fixations=fixations_raw,
                    cached_model=cached_model,
                    index=idx,
                    total=total,
                    overlay_alpha=payload.overlay_alpha,
                    include_raw_saliency=payload.include_raw_saliency,
                )

            async def _on_start(idx: int = i, fid: str = file_id) -> None:
                await _broadcast_batch_progress(idx, total, fid, "running")

            # Acquire/release the slot per image so a single /infer can interleave
            # between images instead of waiting for the whole batch to finish.
            item = await _run_guarded(_run, _on_start)
            if item["status"] == "ok":
                await _broadcast_batch_progress(i, total, file_id, "done", result=item)
            else:
                await _broadcast_batch_progress(i, total, file_id, "error", error=item.get("error"))
            raw.append(item)

        results = [BatchInferResultItem(**item) for item in raw]
        completed = sum(1 for r in results if r.status == "ok")
        failed = len(results) - completed
        logger.info(f"[Batch Done] {completed}/{total} succeeded")
        if completed:
            await stats_store.add_analyses(completed)
            await broadcast_stats()
        return BatchInferResponse(
            results=results,
            completed=completed,
            failed=failed,
            total=len(results),
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[Error] {e}")
        raise HTTPException(status_code=500, detail=str(e))

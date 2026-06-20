"""
Inference routes
"""
from __future__ import annotations

import asyncio
import sys

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from app.backend.api.deps import get_model_cache
from app.backend.core.config import settings
from app.backend.schemas.requests import BatchInferRequest, InferRequest
from app.backend.schemas.responses import BatchInferResponse, BatchInferResultItem, InferResponse
from app.backend.services.image_service import run_batch_inference_sync, run_inference_sync
from app.backend.services.upload_cleanup import max_total_bytes, uploads_stats
from app.backend.websocket.log_stream import WSLogStream
from app.backend.websocket.manager import manager

router = APIRouter()


def _make_progress_cb(loop: asyncio.AbstractEventLoop):
    def progress_cb(current: int, total: int, file_id: str, status: str, error: str | None) -> None:
        asyncio.run_coroutine_threadsafe(
            manager.broadcast({
                "type": "batch_progress",
                "current": current,
                "total": total,
                "file_id": file_id,
                "status": status,
                "error": error,
            }),
            loop,
        )

    return progress_cb


@router.post("/infer", response_model=InferResponse)
async def infer(
    payload: InferRequest,
    cache=Depends(get_model_cache),
) -> InferResponse | JSONResponse:
    """Run DeepGaze inference; broadcast inference logs via WebSocket in real time"""
    matches = list(settings.upload_dir.glob(f"{payload.file_id}.*"))
    if not matches:
        return JSONResponse(status_code=404, content={"error": "Image not found; please upload again"})

    loop = asyncio.get_event_loop()
    log_stream = WSLogStream("info", loop=loop)

    fixations_raw = [{"x": f.x, "y": f.y} for f in payload.fixations]

    try:
        def _run():
            cached_model = cache.get(payload.model, payload.device)
            orig_stdout = sys.stdout
            sys.stdout = log_stream
            try:
                return run_inference_sync(
                    image_path=matches[0],
                    model_name=payload.model,
                    device=payload.device,
                    resize=payload.resize,
                    pixel_per_dva=payload.pixel_per_dva,
                    fixations=fixations_raw,
                    cached_model=cached_model,
                    overlay_alpha=payload.overlay_alpha,
                    include_raw_saliency=payload.include_raw_saliency,
                )
            finally:
                sys.stdout = orig_stdout

        result = await asyncio.to_thread(_run)
        return InferResponse(**result)

    except Exception as e:
        await manager.broadcast({"type": "log", "level": "error", "text": f"[Error] {e}"})
        return JSONResponse(status_code=500, content={"error": str(e)})


@router.post("/infer/batch", response_model=BatchInferResponse)
async def infer_batch(
    payload: BatchInferRequest,
    cache=Depends(get_model_cache),
) -> BatchInferResponse | JSONResponse:
    """Run DeepGaze inference on multiple images sequentially; progress via WebSocket"""
    if len(payload.file_ids) > settings.batch_max_files:
        return JSONResponse(
            status_code=400,
            content={"error": f"At most {settings.batch_max_files} images per batch"},
        )

    _, upload_bytes = uploads_stats()
    if upload_bytes > max_total_bytes():
        return JSONResponse(
            status_code=507,
            content={
                "error": (
                    f"Upload storage exceeds {settings.upload_max_total_mb} MB limit. "
                    "Run cleanup before batch inference."
                ),
            },
        )

    loop = asyncio.get_event_loop()
    log_stream = WSLogStream("info", loop=loop)
    fixations_raw = [{"x": f.x, "y": f.y} for f in payload.fixations]
    progress_cb = _make_progress_cb(loop)

    try:
        def _run():
            cached_model = cache.get(payload.model, payload.device)
            orig_stdout = sys.stdout
            sys.stdout = log_stream
            try:
                return run_batch_inference_sync(
                    file_ids=payload.file_ids,
                    model_name=payload.model,
                    device=payload.device,
                    resize=payload.resize,
                    pixel_per_dva=payload.pixel_per_dva,
                    fixations=fixations_raw,
                    cached_model=cached_model,
                    overlay_alpha=payload.overlay_alpha,
                    include_raw_saliency=payload.include_raw_saliency,
                    progress_cb=progress_cb,
                )
            finally:
                sys.stdout = orig_stdout

        raw = await asyncio.to_thread(_run)
        results = [BatchInferResultItem(**item) for item in raw]
        completed = sum(1 for r in results if r.status == "ok")
        failed = len(results) - completed
        return BatchInferResponse(
            results=results,
            completed=completed,
            failed=failed,
            total=len(results),
        )

    except Exception as e:
        await manager.broadcast({"type": "log", "level": "error", "text": f"[Error] {e}"})
        return JSONResponse(status_code=500, content={"error": str(e)})

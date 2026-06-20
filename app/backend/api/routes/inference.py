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
from app.backend.schemas.requests import InferRequest
from app.backend.schemas.responses import InferResponse
from app.backend.services.image_service import run_inference_sync
from app.backend.websocket.log_stream import WSLogStream
from app.backend.websocket.manager import manager

router = APIRouter()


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
        # Fetch cached model in thread pool, then run blocking inference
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
                )
            finally:
                sys.stdout = orig_stdout

        result = await asyncio.to_thread(_run)
        return InferResponse(**result)

    except Exception as e:
        await manager.broadcast({"type": "log", "level": "error", "text": f"[Error] {e}"})
        return JSONResponse(status_code=500, content={"error": str(e)})

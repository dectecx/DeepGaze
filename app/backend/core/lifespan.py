"""
FastAPI lifespan: application startup / shutdown events.
Preloads the default model (IIE + CPU) on startup so the first inference does not wait for download.
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.backend.core.config import settings
from app.backend.services.model_cache import model_cache


@asynccontextmanager
async def lifespan(app: FastAPI):
    # ── Startup ──────────────────────────────────────────────
    print("[Startup] Initializing DeepGaze Web API...")
    settings.upload_dir.mkdir(parents=True, exist_ok=True)

    # Warm up default model (background task, non-blocking startup)
    import asyncio
    asyncio.create_task(_warmup())

    yield

    # ── Shutdown ──────────────────────────────────────────────
    print("[Shutdown] Clearing model cache...")
    model_cache.clear()


async def _warmup():
    """Preload default model in thread pool"""
    import asyncio
    try:
        await asyncio.to_thread(
            model_cache.get,
            settings.default_model,
            settings.default_device,
        )
        print(f"[Startup] Warmup complete: DeepGaze{settings.default_model} on {settings.default_device}")
    except Exception as e:
        print(f"[Startup] Warmup failed (non-fatal): {e}")

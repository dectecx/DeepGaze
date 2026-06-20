"""
FastAPI lifespan: application startup / shutdown events.
Preloads the default model (IIE + CPU) on startup so the first inference does not wait for download.
"""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.backend.core.config import settings
from app.backend.core.logging_config import setup_logging
from app.backend.services.model_cache import model_cache
from app.backend.services.stats_store import stats_store
from app.backend.services.upload_cleanup import run_cleanup

logger = logging.getLogger("dg.lifespan")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # ── Startup ──────────────────────────────────────────────
    setup_logging(asyncio.get_running_loop())
    logger.info("[Startup] Initializing DeepGaze Web API...")
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    await stats_store.load()

    # ensure_future schedules on the running loop and works across uvicorn versions.
    # Both tasks are tracked so they can be cancelled cleanly on shutdown.
    warmup_task = asyncio.ensure_future(_warmup())
    cleanup_task = asyncio.ensure_future(_cleanup_loop())

    yield

    # ── Shutdown ──────────────────────────────────────────────
    warmup_task.cancel()
    cleanup_task.cancel()
    await asyncio.gather(warmup_task, cleanup_task, return_exceptions=True)
    logger.info("[Shutdown] Clearing model cache...")
    model_cache.clear()


async def _warmup():
    """Preload default model in thread pool"""
    try:
        await asyncio.to_thread(
            model_cache.get,
            settings.default_model,
            settings.default_device,
        )
        logger.info(f"[Startup] Warmup complete: DeepGaze{settings.default_model} on {settings.default_device}")
    except Exception as e:
        logger.warning(f"[Startup] Warmup failed (non-fatal): {e}")


async def _cleanup_loop():
    """Periodically remove expired uploads and enforce storage cap."""
    interval = max(settings.upload_cleanup_interval_seconds, 60)
    logger.info(f"[Startup] Upload cleanup every {interval}s (TTL {settings.upload_ttl_hours}h, cap {settings.upload_max_total_mb} MB)")

    while True:
        await asyncio.sleep(interval)
        try:
            result = await asyncio.to_thread(run_cleanup)
            if result.deleted_count:
                logger.info(
                    f"[cleanup] Removed {result.deleted_count} file(s), "
                    f"freed {result.freed_bytes / (1024 * 1024):.1f} MB"
                )
        except Exception as e:
            logger.error(f"[cleanup] Periodic cleanup failed: {e}")

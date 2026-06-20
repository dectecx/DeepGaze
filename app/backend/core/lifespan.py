"""
FastAPI lifespan：應用程式啟動 / 關閉事件。
啟動時預先載入預設模型（IIE + CPU），讓第一次推論不需等待下載。
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.backend.core.config import settings
from app.backend.services.model_cache import model_cache


@asynccontextmanager
async def lifespan(app: FastAPI):
    # ── 啟動 ──────────────────────────────────────────────
    print("[啟動] DeepGaze Web API 初始化中...")
    settings.upload_dir.mkdir(parents=True, exist_ok=True)

    # 預熱預設模型（背景執行，不阻塞啟動）
    import asyncio
    asyncio.create_task(_warmup())

    yield

    # ── 關閉 ──────────────────────────────────────────────
    print("[關閉] 清除模型快取...")
    model_cache.clear()


async def _warmup():
    """在 thread pool 中預載預設模型"""
    import asyncio
    try:
        await asyncio.to_thread(
            model_cache.get,
            settings.default_model,
            settings.default_device,
        )
        print(f"[啟動] 預熱完成：DeepGaze{settings.default_model} on {settings.default_device}")
    except Exception as e:
        print(f"[啟動] 預熱失敗（非致命）：{e}")

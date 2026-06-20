"""
FastAPI 依賴注入
"""
from __future__ import annotations

from app.backend.services.model_cache import model_cache


def get_model_cache():
    """取得全域模型快取單例"""
    return model_cache

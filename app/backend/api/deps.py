"""
FastAPI dependency injection
"""
from __future__ import annotations

from app.backend.services.model_cache import model_cache


def get_model_cache():
    """Return global model cache singleton"""
    return model_cache

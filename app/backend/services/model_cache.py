"""
Model cache (LRU).
Avoids reloading models on every /api/infer request.
Keyed by (model_name, device); keeps at most settings.model_cache_size instances.
"""
from __future__ import annotations

import logging
from collections import OrderedDict
from threading import Lock
from typing import Any

logger = logging.getLogger("dg.cache")


class ModelLRUCache:
    """Thread-safe LRU model cache"""

    def __init__(self, max_size: int = 2):
        self._max_size = max_size
        self._cache: OrderedDict[tuple[str, str], Any] = OrderedDict()
        self._lock = Lock()

    def get(self, model_name: str, device: str) -> Any:
        """
        Get or load model. Evicts least recently used entry when cache is full.
        This is a blocking sync call; use inside a thread pool (asyncio.to_thread).
        """
        key = (model_name, device)

        with self._lock:
            if key in self._cache:
                self._cache.move_to_end(key)
                return self._cache[key]

        # Load model outside lock (may take tens of seconds)
        model = self._load(model_name, device)

        evicted_device: str | None = None
        with self._lock:
            if key not in self._cache:
                if len(self._cache) >= self._max_size:
                    evicted_key, evicted_model = self._cache.popitem(last=False)
                    logger.info(f"[Cache] Evicted DeepGaze{evicted_key[0]} on {evicted_key[1]}")
                    evicted_device = evicted_key[1]
                    del evicted_model
                self._cache[key] = model
                self._cache.move_to_end(key)
            else:
                # Another thread loaded first; use its result
                model = self._cache[key]
                self._cache.move_to_end(key)

        if evicted_device == "cuda":
            self._free_cuda_memory()

        return model

    def _load(self, model_name: str, device: str) -> Any:
        import deepgaze_pytorch
        import torch
        if device == "cuda" and not torch.cuda.is_available():
            raise RuntimeError("CUDA requested but no GPU is available on this server")
        logger.info(f"[Cache] Loading DeepGaze{model_name} on {device}...")
        model_map = {
            "I":    deepgaze_pytorch.DeepGazeI,
            "IIE":  deepgaze_pytorch.DeepGazeIIE,
            "III":  deepgaze_pytorch.DeepGazeIII,
            "MSDB": deepgaze_pytorch.DeepGazeMSDB,
        }
        if model_name not in model_map:
            raise ValueError(f"Unknown model: {model_name}")
        model = model_map[model_name](pretrained=True).eval().to(device)
        logger.info(f"[Cache] Load complete: DeepGaze{model_name}")
        return model

    def clear(self) -> None:
        with self._lock:
            had_cuda = any(device == "cuda" for _, device in self._cache.keys())
            self._cache.clear()
        if had_cuda:
            self._free_cuda_memory()

    @staticmethod
    def _free_cuda_memory() -> None:
        """Return freed GPU blocks to the driver after eviction/clear.

        Safe to call while a model is still in use: ``empty_cache`` only releases
        cached blocks that are no longer referenced.
        """
        import gc

        import torch

        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

    def status(self) -> dict[str, object]:
        with self._lock:
            return {
                "cached": [
                    {"model": model_name, "device": device}
                    for model_name, device in self._cache.keys()
                ],
                "cache_size": len(self._cache),
                "max_size": self._max_size,
            }

    @property
    def size(self) -> int:
        return len(self._cache)


# Global singleton; lifecycle managed by lifespan
from app.backend.core.config import settings
model_cache = ModelLRUCache(max_size=settings.model_cache_size)

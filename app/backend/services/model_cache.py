"""
模型快取（LRU）
解決每次 /api/infer 重新載入模型的效能問題。
按 (model_name, device) 做 key，最多保留 settings.model_cache_size 個實例。
"""
from __future__ import annotations

from collections import OrderedDict
from threading import Lock
from typing import Any


class ModelLRUCache:
    """執行緒安全的 LRU 模型快取"""

    def __init__(self, max_size: int = 2):
        self._max_size = max_size
        self._cache: OrderedDict[tuple[str, str], Any] = OrderedDict()
        self._lock = Lock()

    def get(self, model_name: str, device: str) -> Any:
        """
        取得或載入模型。若快取已滿則淘汰最久未使用的實例。
        此方法為同步阻塞，應在 thread pool 中呼叫（asyncio.to_thread）。
        """
        key = (model_name, device)

        with self._lock:
            if key in self._cache:
                self._cache.move_to_end(key)
                return self._cache[key]

        # 在鎖外載入模型（可能耗時數十秒）
        model = self._load(model_name, device)

        with self._lock:
            if key not in self._cache:
                if len(self._cache) >= self._max_size:
                    evicted_key, evicted_model = self._cache.popitem(last=False)
                    print(f"[快取] 淘汰 DeepGaze{evicted_key[0]} on {evicted_key[1]}")
                    del evicted_model
                self._cache[key] = model
                self._cache.move_to_end(key)
            else:
                # 另一個執行緒搶先載入了，使用其結果
                model = self._cache[key]
                self._cache.move_to_end(key)

        return model

    def _load(self, model_name: str, device: str) -> Any:
        import deepgaze_pytorch
        print(f"[快取] 載入 DeepGaze{model_name} on {device}...")
        model_map = {
            "I":    deepgaze_pytorch.DeepGazeI,
            "IIE":  deepgaze_pytorch.DeepGazeIIE,
            "III":  deepgaze_pytorch.DeepGazeIII,
            "MSDB": deepgaze_pytorch.DeepGazeMSDB,
        }
        if model_name not in model_map:
            raise ValueError(f"未知模型：{model_name}")
        model = model_map[model_name](pretrained=True).eval().to(device)
        print(f"[快取] 載入完成：DeepGaze{model_name}")
        return model

    def clear(self) -> None:
        with self._lock:
            self._cache.clear()

    @property
    def size(self) -> int:
        return len(self._cache)


# 全域單例，由 lifespan 管理生命週期
from app.backend.core.config import settings
model_cache = ModelLRUCache(max_size=settings.model_cache_size)

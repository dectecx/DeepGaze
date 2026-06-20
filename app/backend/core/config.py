"""
Application settings.
Uses pydantic-settings; supports .env file and environment variable overrides.
"""
from __future__ import annotations

from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_DIR = Path(__file__).parent.parent
_ROOT = _BACKEND_DIR.parent.parent  # DeepGaze/


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Paths
    root_dir: Path = _ROOT
    upload_dir: Path = _ROOT / "app" / "uploads"
    centerbias_path: Path = _ROOT / "centerbias_mit1003.npy"
    # Persistent usage counters (cumulative visits + analyses)
    stats_file: Path = _ROOT / "app" / "data" / "stats.json"

    # CORS: allow frontend dev server in development; set explicit origins in production
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # Inference defaults (used by startup warm-up)
    default_model: str = "IIE"
    default_device: str = "cpu"

    # Model cache: LRU max concurrent model instances (each ~1-4 GB VRAM/RAM)
    model_cache_size: int = 2

    # Max inference calls running at once (heavy model forwards); 1 serializes
    # them to avoid RAM/VRAM exhaustion under parallel requests.
    max_concurrent_inferences: int = Field(1, ge=1, description="Max concurrent inference executions")

    # Batch inference: max images per /api/infer/batch request
    batch_max_files: int = 20

    # Upload storage and cleanup
    upload_ttl_hours: float = 24.0
    upload_cleanup_interval_seconds: int = 3600
    upload_max_total_mb: int = 100
    upload_max_file_mb: int = 20

    # WebSocket log broadcast: per-client queue depth and per-send timeout.
    # A slow client's queue drops the oldest message past the cap; a send that
    # exceeds the timeout drops that client.
    ws_log_queue_maxsize: int = Field(1000, ge=1, description="Max queued messages per WebSocket client")
    ws_send_timeout_seconds: float = Field(10.0, gt=0, description="Per-message WebSocket send timeout (seconds)")

    @field_validator("upload_dir", mode="before")
    @classmethod
    def _ensure_upload_dir(cls, v: Path) -> Path:
        p = Path(v)
        p.mkdir(parents=True, exist_ok=True)
        return p


settings = Settings()

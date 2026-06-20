"""
應用程式設定
使用 pydantic-settings，支援 .env 檔案與環境變數覆寫。
"""
from __future__ import annotations

from pathlib import Path
from typing import Annotated

from pydantic import field_validator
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

    # 路徑
    root_dir: Path = _ROOT
    upload_dir: Path = _ROOT / "app" / "uploads"
    centerbias_path: Path = _ROOT / "centerbias_mit1003.npy"

    # CORS：開發時允許前端 dev server，生產環境請設定具體 origin
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # 推論預設值
    default_model: str = "IIE"
    default_device: str = "cpu"
    default_max_side: int = 1024
    default_pixel_per_dva: float = 35.0

    # 模型快取：LRU 最多同時保留幾個模型實例（每個約 1-4 GB VRAM/RAM）
    model_cache_size: int = 2

    @field_validator("upload_dir", mode="before")
    @classmethod
    def _ensure_upload_dir(cls, v: Path) -> Path:
        p = Path(v)
        p.mkdir(parents=True, exist_ok=True)
        return p


settings = Settings()

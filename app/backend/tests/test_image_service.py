"""Tests for image_service helpers."""
from __future__ import annotations

import io

from PIL import Image

from app.backend.services.image_service import resolve_upload_path, save_upload


def test_resolve_upload_path_found(upload_dir, write_upload):
    write_upload(upload_dir / "abc123.png", b"img")
    path = resolve_upload_path("abc123")
    assert path is not None
    assert path.name == "abc123.png"


def test_resolve_upload_path_missing(upload_dir):
    assert resolve_upload_path("nonexistent-id") is None


def _image_bytes(fmt: str) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), (120, 30, 30)).save(buf, format=fmt)
    return buf.getvalue()


def test_save_upload_uses_png_extension(upload_dir):
    file_id, dest = save_upload(_image_bytes("PNG"))
    assert dest.suffix == ".png"
    assert dest.parent == upload_dir
    assert dest.exists()
    assert dest.stem == file_id


def test_save_upload_uses_jpg_for_jpeg(upload_dir):
    _, dest = save_upload(_image_bytes("JPEG"))
    assert dest.suffix == ".jpg"
    assert dest.exists()


def test_save_upload_falls_back_to_png_for_invalid_content(upload_dir):
    _, dest = save_upload(b"definitely not an image")
    assert dest.suffix == ".png"
    assert dest.exists()

"""Tests for image_service helpers."""
from __future__ import annotations

import io

from PIL import Image

import pytest

from app.backend.services.image_service import (
    resolve_upload_path,
    save_upload,
    validate_and_prepare_upload,
)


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


def test_validate_and_prepare_upload_png():
    image, preview, ext = validate_and_prepare_upload(_image_bytes("PNG"))
    assert ext == ".png"
    assert image.shape == (8, 8, 3)
    assert preview.startswith("data:image/png;base64,")


def test_validate_and_prepare_upload_jpeg():
    _, _, ext = validate_and_prepare_upload(_image_bytes("JPEG"))
    assert ext == ".jpg"


def test_validate_and_prepare_upload_rejects_invalid_content():
    with pytest.raises(ValueError):
        validate_and_prepare_upload(b"definitely not an image")


def test_save_upload_writes_with_given_extension(upload_dir):
    file_id, dest = save_upload(b"image-bytes", ".png")
    assert dest.suffix == ".png"
    assert dest.parent == upload_dir
    assert dest.exists()
    assert dest.stem == file_id

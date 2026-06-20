"""Tests for inference_utils (no GPU / model weights required)."""
from __future__ import annotations

import base64
import io
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from scipy.special import logsumexp

from app.backend.services.inference_utils import (
    _load_centerbias_template,
    _select_fixation_history,
    density_to_png_b64,
    density_to_png_bytes,
    image_to_png_b64,
    image_to_tensor,
    load_image,
    maybe_resize,
    prepare_centerbias,
)


def test_maybe_resize_no_resize():
    img = np.zeros((100, 200, 3), dtype=np.uint8)
    result = maybe_resize(img, max_side=None)
    assert result.shape == img.shape


def test_maybe_resize_scales_long_side():
    img = np.zeros((100, 500, 3), dtype=np.uint8)
    result = maybe_resize(img, max_side=200)
    assert max(result.shape[:2]) == 200


def test_maybe_resize_unchanged_when_within_limit():
    img = np.zeros((100, 180, 3), dtype=np.uint8)
    result = maybe_resize(img, max_side=200)
    assert result.shape == img.shape


def test_prepare_centerbias_no_file(tmp_path: Path):
    img = np.zeros((64, 64, 3), dtype=np.uint8)
    cb = prepare_centerbias(img, tmp_path / "centerbias_mit1003.npy")
    assert cb.shape == (64, 64)
    assert cb.dtype == np.float64
    assert np.isclose(np.exp(cb).sum(), 1.0)


def test_prepare_centerbias_with_file(tmp_path: Path):
    template = np.ones((32, 32), dtype=np.float64)
    np.save(tmp_path / "centerbias_mit1003.npy", template)
    img = np.zeros((64, 64, 3), dtype=np.uint8)
    cb = prepare_centerbias(img, tmp_path / "centerbias_mit1003.npy")
    assert cb.shape == (64, 64)
    assert np.isclose(logsumexp(cb), 0.0, atol=1e-6)


def test_prepare_centerbias_template_is_cached(tmp_path: Path):
    path = tmp_path / "centerbias_mit1003.npy"
    np.save(path, np.ones((32, 32), dtype=np.float64))
    img = np.zeros((48, 48, 3), dtype=np.uint8)

    prepare_centerbias(img, path)
    info_before = _load_centerbias_template.cache_info()
    prepare_centerbias(img, path)
    info_after = _load_centerbias_template.cache_info()

    # Second call should hit the cache rather than reload from disk
    assert info_after.hits == info_before.hits + 1


def test_load_image_roundtrip(tmp_path: Path):
    path = tmp_path / "sample.png"
    arr = np.full((8, 12, 3), 128, dtype=np.uint8)
    Image.fromarray(arr).save(path)
    loaded = load_image(path)
    assert loaded.shape == (8, 12, 3)
    assert loaded.dtype == np.uint8


def test_image_to_png_b64_returns_data_uri():
    img = np.zeros((4, 4, 3), dtype=np.uint8)
    uri = image_to_png_b64(img)
    assert uri.startswith("data:image/png;base64,")
    raw = base64.b64decode(uri.split(",", 1)[1])
    assert raw[:8] == b"\x89PNG\r\n\x1a\n"


def test_density_to_png_bytes_returns_png():
    img = np.zeros((16, 16, 3), dtype=np.uint8)
    log_density = np.zeros((16, 16), dtype=np.float64)
    png = density_to_png_bytes(img, log_density, alpha=0.5)
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    decoded = np.array(Image.open(io.BytesIO(png)).convert("RGB"))
    assert decoded.shape == (16, 16, 3)


def test_density_to_png_bytes_matches_input_dimensions():
    # Non-square image to catch any width/height transposition or tight-crop drift
    img = np.full((20, 35, 3), 100, dtype=np.uint8)
    log_density = np.random.randn(20, 35).astype(np.float64)
    png = density_to_png_bytes(img, log_density, alpha=0.5)
    out = np.array(Image.open(io.BytesIO(png)))
    assert out.shape[:2] == img.shape[:2]


def test_density_to_png_bytes_alpha_zero_keeps_original():
    img = np.full((10, 10, 3), 128, dtype=np.uint8)
    log_density = np.random.randn(10, 10).astype(np.float64)
    png = density_to_png_bytes(img, log_density, alpha=0.0)
    out = np.array(Image.open(io.BytesIO(png)).convert("RGB"))
    # With alpha=0 the overlay contributes nothing; output equals the original
    assert np.allclose(out, img, atol=1)


def test_density_to_png_b64_wraps_overlay():
    img = np.zeros((8, 8, 3), dtype=np.uint8)
    log_density = np.random.randn(8, 8).astype(np.float64)
    uri = density_to_png_b64(img, log_density, alpha=0.3)
    assert uri.startswith("data:image/png;base64,")


def test_density_to_raw_png_bytes_returns_jet_colormap():
    from app.backend.services.inference_utils import density_to_raw_png_bytes

    log_density = np.array([[0.0, 1.0], [2.0, 3.0]], dtype=np.float64)
    png = density_to_raw_png_bytes(log_density)
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    img = np.array(Image.open(io.BytesIO(png)))
    assert img.shape == (2, 2, 3)


def test_density_to_raw_png_b64_returns_data_uri():
    from app.backend.services.inference_utils import density_to_raw_png_b64

    log_density = np.zeros((4, 4), dtype=np.float64)
    uri = density_to_raw_png_b64(log_density)
    assert uri.startswith("data:image/png;base64,")


def test_select_fixation_history_enough_fixations():
    # DeepGaze III: included_fixations = [-1, -2, -3, -4]
    fx = np.array([10, 20, 30, 40, 50], dtype=np.float32)
    fy = np.array([11, 21, 31, 41, 51], dtype=np.float32)
    hx, hy = _select_fixation_history(fx, fy, [-1, -2, -3, -4])
    assert hx.tolist() == [50, 40, 30, 20]
    assert hy.tolist() == [51, 41, 31, 21]


def test_select_fixation_history_too_few_pads_nan():
    # Only two fixations available but four required → older ones become NaN
    fx = np.array([10, 20], dtype=np.float32)
    fy = np.array([11, 21], dtype=np.float32)
    hx, hy = _select_fixation_history(fx, fy, [-1, -2, -3, -4])
    assert hx.tolist()[:2] == [20, 10]
    assert np.isnan(hx[2]) and np.isnan(hx[3])
    assert np.isnan(hy[2]) and np.isnan(hy[3])


def test_select_fixation_history_single_fixation_no_index_error():
    # Regression: a single fixation must not raise "index out of bounds"
    fx = np.array([15], dtype=np.float32)
    fy = np.array([25], dtype=np.float32)
    hx, hy = _select_fixation_history(fx, fy, [-1, -2, -3, -4])
    assert hx[0] == 15 and hy[0] == 25
    assert np.isnan(hx[1:]).all()
    assert np.isnan(hy[1:]).all()


def test_image_to_tensor_shape_and_dtype():
    torch = pytest.importorskip("torch")
    img = np.ones((10, 20, 3), dtype=np.uint8)
    tensor = image_to_tensor(img, "cpu")
    assert tensor.shape == (1, 3, 10, 20)
    assert tensor.dtype == torch.float32

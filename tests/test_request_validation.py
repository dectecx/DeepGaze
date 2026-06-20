"""Tests for request schema validation (security: file_id must be a UUID)."""
from __future__ import annotations

import uuid

import pytest
from pydantic import ValidationError

from app.backend.schemas.requests import BatchInferRequest, InferRequest


def test_infer_request_accepts_valid_uuid():
    fid = str(uuid.uuid4())
    req = InferRequest(file_id=fid)
    assert req.file_id == fid


@pytest.mark.parametrize(
    "bad",
    [
        "*",
        "../secret",
        "..\\secret",
        "abc/def",
        "not-a-uuid",
        "",
    ],
)
def test_infer_request_rejects_non_uuid(bad):
    with pytest.raises(ValidationError):
        InferRequest(file_id=bad)


def test_batch_infer_request_accepts_valid_uuids():
    ids = [str(uuid.uuid4()), str(uuid.uuid4())]
    req = BatchInferRequest(file_ids=ids)
    assert req.file_ids == ids


def test_batch_infer_request_rejects_bad_element():
    with pytest.raises(ValidationError):
        BatchInferRequest(file_ids=[str(uuid.uuid4()), "*"])


def test_batch_infer_request_rejects_empty_list():
    with pytest.raises(ValidationError):
        BatchInferRequest(file_ids=[])

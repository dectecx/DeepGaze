"""
Health check & system info routes
"""
from __future__ import annotations

import sys

from fastapi import APIRouter

from app.backend.schemas.responses import HealthResponse, ModelsStatusResponse, SystemResponse
from app.backend.services.model_cache import model_cache

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse()


@router.get("/system", response_model=SystemResponse)
async def system_info() -> SystemResponse:
    import torch
    return SystemResponse(
        cuda_available=torch.cuda.is_available(),
        cuda_device=torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
        python_version=sys.version.split()[0],
        torch_version=torch.__version__,
    )


@router.get("/models", response_model=ModelsStatusResponse)
async def models_status() -> ModelsStatusResponse:
    return ModelsStatusResponse(**model_cache.status())

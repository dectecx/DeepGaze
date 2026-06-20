"""
DeepGaze Web UI — FastAPI entry point.
See api/routes/, services/, and websocket/ for business logic.
"""
from __future__ import annotations

import sys
from pathlib import Path

# Add project root to Python path (for deepgaze_pytorch imports)
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.backend.api.routes import health, images, inference, stats
from app.backend.core.config import settings
from app.backend.core.lifespan import lifespan
from app.backend.websocket.log_stream import router as ws_router

app = FastAPI(title="DeepGaze UI", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    """Return all HTTP errors in the unified {"error": ...} shape."""
    return JSONResponse(status_code=exc.status_code, content={"error": exc.detail})

app.include_router(health.router,     prefix="/api", tags=["system"])
app.include_router(images.router,     prefix="/api", tags=["images"])
app.include_router(inference.router,  prefix="/api", tags=["inference"])
app.include_router(stats.router,      prefix="/api", tags=["stats"])
app.include_router(ws_router,                        tags=["websocket"])

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.backend.main:app", host="0.0.0.0", port=8000, reload=True)

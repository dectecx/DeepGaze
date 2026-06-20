"""
Logging configuration.

Replaces the previous `sys.stdout` hijacking with a standard `logging` setup:
- A console handler (timestamps + levels) for the server log.
- A WebSocket handler that broadcasts each record to connected clients in real time.

Application code should log via ``logging.getLogger("dg.<area>")``; all such
loggers propagate to the ``dg`` parent where the handlers are attached.
"""
from __future__ import annotations

import asyncio
import logging

from app.backend.websocket.manager import manager

logger = logging.getLogger("dg")

# logging level → WebSocket log level understood by the frontend
_LEVEL_TO_WS = {
    logging.WARNING: "warn",
    logging.ERROR: "error",
    logging.CRITICAL: "error",
}


class WebSocketLogHandler(logging.Handler):
    """Broadcast each emitted log record to all WebSocket clients.

    Thread-safe: inference runs in a worker thread, so broadcasts are scheduled
    onto the main event loop via ``run_coroutine_threadsafe``.
    """

    def __init__(self, loop: asyncio.AbstractEventLoop) -> None:
        super().__init__()
        self._loop = loop

    def emit(self, record: logging.LogRecord) -> None:
        try:
            text = record.getMessage()
            level = _LEVEL_TO_WS.get(record.levelno, "info")
            if self._loop.is_running():
                asyncio.run_coroutine_threadsafe(
                    manager.broadcast({"type": "log", "level": level, "text": text}),
                    self._loop,
                )
        except Exception:  # never let logging raise
            self.handleError(record)


def setup_logging(loop: asyncio.AbstractEventLoop, level: int = logging.INFO) -> None:
    """Configure the ``dg`` logger with console + WebSocket handlers (idempotent)."""
    logger.setLevel(level)
    logger.propagate = False

    if not any(
        isinstance(h, logging.StreamHandler) and not isinstance(h, WebSocketLogHandler)
        for h in logger.handlers
    ):
        console = logging.StreamHandler()
        console.setFormatter(
            logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
        )
        logger.addHandler(console)

    # Rebind the WebSocket handler (the event loop may differ across reloads)
    logger.handlers = [h for h in logger.handlers if not isinstance(h, WebSocketLogHandler)]
    logger.addHandler(WebSocketLogHandler(loop))

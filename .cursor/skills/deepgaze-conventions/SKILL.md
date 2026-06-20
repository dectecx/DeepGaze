---
name: deepgaze-conventions
description: DeepGaze project engineering conventions for the FastAPI backend and Vue 3 frontend — upstream boundaries, input validation and path safety, logging to WebSocket, async patterns, unified error responses, upload handling, frontend resource bounds, and test layout. Use when implementing or reviewing backend/frontend changes in this repository, or when unsure which file owns a responsibility.
disable-model-invocation: true
---

# DeepGaze Conventions

The authoritative, always-applied standards live in the rule files and `AGENTS.md`. This skill is a quick index to them.

## Upstream Boundaries (`.cursor/rules/upstream.mdc`)

- `deepgaze_pytorch/`, `hubconf.py`, `setup.py` are upstream and read-only.
- Wrap all model calls in `app/backend/services/inference_utils.py`; get models via `model_cache.get(...)`.

## Backend (`.cursor/rules/backend.mdc`)

- Layered: routes validate I/O only; business logic in `services/` (pure Python, no FastAPI imports).
- Constrain client identifiers (`file_id`) to UUID at the schema level; confirm resolved paths stay inside `settings.upload_dir`.
- Log via `logging.getLogger("dg.<area>")`; never `print()` or reassign `sys.stdout`. Run inference in `asyncio.to_thread()`.
- Use `asyncio.get_running_loop()`; keep references to background tasks and cancel them on shutdown.
- Raise `HTTPException`; errors return the unified `{"error": ...}` shape via the global handler.
- Uploads: enforce the size cap while stream-reading, validate content before writing to disk, check capacity before persisting.
- Read all settings from `core/config.py`; do not hardcode paths/ports/devices.

## Frontend (`.cursor/rules/frontend.mdc`)

- All HTTP through `src/api/deepgaze.ts`; surface errors via the shared `getErrorMessage` helper.
- WebSocket URL computed dynamically; reconnect with capped exponential backoff.
- Bound client-side growth: cap log buffers, use LRU for image caches, clean up in `onUnmounted`.
- No `any`; narrow `unknown` or declare local interfaces for missing DOM types.

## Tests

- Backend tests in `app/backend/tests/` (`pytest`), with services kept GPU-free; frontend tests under `app/frontend`.

## Reference Docs

- Architecture and directory structure: `docs/architecture.md`
- REST + WebSocket API: `docs/api.md`

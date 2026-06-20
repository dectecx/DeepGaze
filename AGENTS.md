# AGENTS.md — AI Agent Guidelines

This document is for AI agents such as Cursor, Claude, and ChatGPT.
After reading this file, see [docs/architecture.md](docs/architecture.md) for system architecture.

---

## Project Overview

**DeepGaze** is a visual saliency analysis web application built on [matthias-k/DeepGaze](https://github.com/matthias-k/DeepGaze), with added:
- FastAPI backend (REST API + WebSocket real-time logs)
- Vue 3 frontend (image upload, saliency map display, fixation path editing)

### Tech Stack

| Layer | Technology |
|-------|------------|
| Models | PyTorch, deepgaze_pytorch package |
| Backend | FastAPI + Pydantic v2 + uvicorn |
| Frontend | Vue 3 + TypeScript + Vite + axios |
| Deployment | Docker Compose (optional) |

---

## ★ Upstream Boundary Rules (Most Important)

### Files That Must Not Be Modified

The following files come directly from upstream; **AI agents must not modify them**:

```
deepgaze_pytorch/          ← Core model package, read-only
hubconf.py
setup.py
README.md
Examples.ipynb
train_deepgaze3.ipynb
figures/
```

### Correct Approach

- **Do not** add custom code under `deepgaze_pytorch/`
- **Do not** modify any `.py` files under `deepgaze_pytorch/`
- Wrap all `deepgaze_pytorch` calls via `app/backend/services/inference_utils.py`
- To add inference features, implement in `app/backend/services/` and import `deepgaze_pytorch`

### Exceptions (Rare)

If you must modify an upstream file (e.g. bug fix), add a marker at the top of the file:
```python
# [CUSTOM MODIFICATION] reason: <description> date: YYYY-MM-DD
```
And record it in the "Modified Upstream Files" section of [UPSTREAM.md](UPSTREAM.md).

---

## Layer Responsibilities

### `app/backend/` — Backend (modifiable)

| Module | Responsibility | Modification Rules |
|--------|----------------|-------------------|
| `main.py` | Router mounting and app creation only | Keep < 30 lines; no business logic here |
| `core/config.py` | Environment variables and settings | Add new settings to the Settings class |
| `core/lifespan.py` | Startup/shutdown events | Put warm-up logic here |
| `api/routes/` | HTTP routes | Each router only: validate request, call service, return response |
| `schemas/` | Pydantic request/response types | Sync frontend `api/deepgaze.ts` when adding fields |
| `services/inference_utils.py` | Shared inference logic | Centralize all deepgaze_pytorch calls here |
| `services/model_cache.py` | LRU model cache | Do not modify cache dict directly; use `.get()` |
| `services/image_service.py` | Image processing | Use inference_utils helper functions |
| `websocket/` | WebSocket connection management | `manager` is a global singleton |

### `app/frontend/` — Frontend (modifiable)

| Module | Responsibility | Modification Rules |
|--------|----------------|-------------------|
| `src/api/deepgaze.ts` | All HTTP calls | Components must not use axios directly; go through this module |
| `src/composables/useLogSocket.ts` | WebSocket connection | WS URL must be computed dynamically, not hardcoded |
| `src/components/` | UI components | Move business logic to composables; keep components thin |
| `src/App.vue` | Main app entry | Keep state management here; child components use props/emit |

---

## Agent Behavior Guidelines

### Adding a New API Endpoint

1. Add request schema in `app/backend/schemas/requests.py`
2. Add response schema in `app/backend/schemas/responses.py`
3. Add or modify router in `app/backend/api/routes/`
4. Add business logic in `app/backend/services/`
5. Update `app/frontend/src/api/deepgaze.ts` with the corresponding function
6. Update [docs/api.md](docs/api.md)

### Adding Model Support

1. Wait for upstream to add the model, then sync via `git checkout upstream/main -- deepgaze_pytorch/`
2. Add a dispatch case in `run_model()` in `app/backend/services/inference_utils.py`
3. Add the new model name to the `model` Literal in `app/backend/schemas/requests.py`
4. Add an option in `app/frontend/src/components/ModelConfig.vue`

### Modifying Inference Logic

- Make all changes in `app/backend/services/inference_utils.py`
- **Do not** modify model files under `deepgaze_pytorch/` directly
- For custom pre/post-processing, extend `image_service.py`

### WebSocket / Log

- Application code logs via `logging.getLogger("dg.<area>")`; do not use `print`
- `core/logging_config.py` attaches a `WebSocketLogHandler` to the `dg` logger that broadcasts each record to clients (no `sys.stdout` replacement)
- `setup_logging()` runs once in `lifespan` startup with the running event loop
- Inference must run in `asyncio.to_thread()`; logging is thread-safe and broadcasts are scheduled onto the main loop
- Broadcast via `manager.broadcast()`; `manager` is a global singleton

---

## Notes

### Performance

- **Model cache**: `model_cache.get(model_name, device)` is thread-safe; first call downloads and caches the model
- **Do not recreate models on every inference**: use `model_cache`; do not call `deepgaze_pytorch.DeepGazeX(pretrained=True)` in route handlers
- **asyncio.to_thread**: all blocking I/O and model inference must run in the thread pool

### CORS

- Development: `config.cors_origins` defaults to `http://localhost:5173`
- Production: set `CORS_ORIGINS=["https://your-domain.com"]`

### Upload Directory

- Default: `app/uploads/` (relative to project root)
- Excluded by `.gitignore`; not version-controlled
- Use a volume for persistence in Docker deployments

### Input Validation

- Client-supplied identifiers (e.g. `file_id`) are constrained to UUID at the schema level; resolved upload paths are confirmed to stay inside `settings.upload_dir`
- HTTP errors are raised as `HTTPException` and returned in the unified `{"error": ...}` shape

### Testing

- Backend tests live in `app/backend/tests/` and run with `pytest`; they cover pure-Python services and schema validation without a GPU
- Frontend tests are managed separately under `app/frontend`

---

## Documentation Index

| Document | Contents |
|----------|----------|
| [docs/architecture.md](docs/architecture.md) | Architecture diagram, directory structure, data flow |
| [docs/api.md](docs/api.md) | REST + WebSocket API reference |
| [docs/development.md](docs/development.md) | Local development setup |
| [docs/deployment.md](docs/deployment.md) | Docker and production deployment |
| [docs/upstream-sync.md](docs/upstream-sync.md) | Upstream update SOP |
| [UPSTREAM.md](UPSTREAM.md) | Upstream file list and modification log |

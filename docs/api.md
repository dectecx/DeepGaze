# API Reference

## Basic Information

| Item | Value |
|------|-------|
| Base URL | `http://localhost:8000` |
| Format | JSON |
| Docs UI | `http://localhost:8000/docs` (Swagger) |
| Alternative docs | `http://localhost:8000/redoc` |

### Error format

All HTTP error responses (4xx/5xx) use a unified body:

```json
{ "error": "Human-readable message" }
```

Exception: request validation failures return FastAPI's default 422 body
(`{ "detail": [...] }`) with field-level information.

---

## REST API

### GET /api/health

Health check.

**Response**
```json
{ "status": "ok" }
```

---

### GET /api/system

Query system information (CUDA / Python / Torch versions).

**Response**
```json
{
  "cuda_available": false,
  "cuda_device": null,
  "python_version": "3.11.9",
  "torch_version": "2.3.0+cpu"
}
```

---

### GET /api/models

Query which models are currently cached in memory.

**Response**
```json
{
  "cached": [
    { "model": "IIE", "device": "cpu" }
  ],
  "cache_size": 1,
  "max_size": 2
}
```

---

### POST /api/upload

Upload an image and return a `file_id` for subsequent inference.

**Request**: `multipart/form-data`
| Field | Type | Description |
|-------|------|-------------|
| `file` | File | Image file (JPG / PNG / WEBP, etc.) |

**Response**
```json
{
  "file_id": "550e8400-e29b-41d4-a716-446655440000",
  "filename": "photo.jpg",
  "width": 1024,
  "height": 768,
  "preview": "data:image/png;base64,..."
}
```

**Error responses**
| Status code | Description |
|-------------|-------------|
| 400 | Invalid or unsupported image file (content fails to decode) |
| 413 | Single file exceeds `upload_max_file_mb` (default 20 MB) |
| 507 | Storage full; cannot make room within `upload_max_total_mb` (default 100 MB) |

---

### GET /api/uploads/status

Query upload directory usage and configured limits.

**Response**
```json
{
  "file_count": 3,
  "total_bytes": 5242880,
  "max_total_mb": 100,
  "max_file_mb": 20,
  "batch_max_files": 20,
  "usage_percent": 5.0,
  "upload_ttl_hours": 24.0,
  "upload_cleanup_interval_seconds": 3600
}
```

---

### DELETE /api/uploads/{file_id}

Delete a single uploaded image by `file_id`. Use this to cancel a **pending** batch item before inference reaches it; if the file is already removed when the batch worker runs, that image is skipped without running the model.

**Response**
```json
{ "deleted": true, "file_id": "550e8400-e29b-41d4-a716-446655440000" }
```

| Code | When |
|------|------|
| 404 | Upload not found |
| 422 | `file_id` is not a valid UUID |

---

### POST /api/uploads/cleanup

Manually delete uploaded files by age, then enforce the total size cap (oldest first).

**Request** (JSON)
```json
{ "max_age_minutes": 60 }
```

| Field | Type | Description |
|-------|------|-------------|
| `max_age_minutes` | float (≥ 0) | Delete files older than this many minutes; **0 deletes all uploads** |

**Response**
```json
{
  "deleted_count": 2,
  "freed_bytes": 3145728,
  "remaining_count": 1,
  "remaining_bytes": 2097152
}
```

**Automatic cleanup** (background): runs every `upload_cleanup_interval_seconds` (default 3600), removes files older than `upload_ttl_hours` (default 24), then deletes oldest files until total size ≤ `upload_max_total_mb` (default 100).

Configurable via environment variables / `app/backend/.env` (pydantic-settings):  
`UPLOAD_TTL_HOURS`, `UPLOAD_CLEANUP_INTERVAL_SECONDS`, `UPLOAD_MAX_TOTAL_MB`, `UPLOAD_MAX_FILE_MB`, `BATCH_MAX_FILES`.

---

### GET /api/stats

Current online count plus cumulative usage counters.

**Response**
```json
{
  "online": 3,
  "total_visits": 142,
  "total_analyses": 587
}
```

| Field | Description |
|-------|-------------|
| `online` | Clients currently connected to `/ws/log` (in-memory, not persisted) |
| `total_visits` | Cumulative page visits (client dedupes within a 4h window per browser) |
| `total_analyses` | Cumulative images analyzed (single `+1`, batch `+completed`) |

Counters persist in `app/data/stats.json` (JSON + atomic write, guarded by an `asyncio.Lock`). This is correct for a single uvicorn worker; multiple worker processes would need a shared store (SQLite/Redis). Any change to a counter or the online count is broadcast as a `stats` WebSocket message.

---

### POST /api/stats/visit

Record one page visit and broadcast the updated stats. The client only calls this when more than 4h has elapsed since its last counted visit (tracked in `localStorage`), so reloads do not inflate the count.

**Response**: same shape as `GET /api/stats`.

---

### POST /api/infer

Run DeepGaze inference and return a saliency map.

**Request** (JSON)
```json
{
  "file_id": "550e8400-e29b-41d4-a716-446655440000",
  "model": "IIE",
  "device": "cpu",
  "resize": 1024,
  "pixel_per_dva": 35.0,
  "overlay_alpha": 0.5,
  "include_raw_saliency": false,
  "fixations": []
}
```

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `file_id` | string (UUID) | required | ID returned by the `upload` endpoint; must be a valid UUID |
| `model` | `"I" \| "IIE" \| "III" \| "MSDB"` | `"IIE"` | DeepGaze version |
| `device` | `"cpu" \| "cuda"` | `"cpu"` | Inference device |
| `resize` | int \| null | `null` | Max pixels on the long edge; null means no resize |
| `pixel_per_dva` | float | `35.0` | Pixels per degree of visual angle (required for MSDB) |
| `overlay_alpha` | float | `0.5` | Saliency overlay opacity (0–1) |
| `include_raw_saliency` | bool | `false` | When true, also return pure jet colormap in `saliency_raw` |
| `fixations` | `[{x, y}]` | `[]` | Fixation history (used by III model) |

**Response**
```json
{
  "original": "data:image/png;base64,...",
  "saliency": "data:image/png;base64,...",
  "saliency_raw": "data:image/png;base64,...",
  "width": 1024,
  "height": 768
}
```

`saliency_raw` is present only when `include_raw_saliency` is `true`.

**Error responses**
| Status code | Description |
|-------------|-------------|
| 400 | `device: "cuda"` requested but no GPU is available on the server |
| 404 | file_id not found for the corresponding image |
| 422 | Invalid request body (e.g. `file_id` is not a valid UUID) |
| 500 | Inference failed (model load error, etc.) |

---

### POST /api/infer/batch

Run DeepGaze inference on multiple uploaded images sequentially (web version of `predict_batch.py`).  
Progress is broadcast via WebSocket (`batch_progress` messages) and inference logs (`log` messages).

**Request** (JSON)
```json
{
  "file_ids": [
    "550e8400-e29b-41d4-a716-446655440000",
    "661f9511-f3ac-52e5-b827-557766551111"
  ],
  "model": "IIE",
  "device": "cpu",
  "resize": 1024,
  "pixel_per_dva": 35.0,
  "overlay_alpha": 0.5,
  "include_raw_saliency": false,
  "fixations": []
}
```

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `file_ids` | string[] (UUID) | required | IDs returned by the `upload` endpoint; each must be a valid UUID (max 20 by default) |
| `model` | `"I" \| "IIE" \| "III" \| "MSDB"` | `"IIE"` | DeepGaze version |
| `device` | `"cpu" \| "cuda"` | `"cpu"` | Inference device |
| `resize` | int \| null | `null` | Max pixels on the long edge; null means no resize |
| `pixel_per_dva` | float | `35.0` | Pixels per degree of visual angle (required for MSDB) |
| `overlay_alpha` | float | `0.5` | Saliency overlay opacity (0–1) |
| `include_raw_saliency` | bool | `false` | When true, each ok result includes `saliency_raw` |
| `fixations` | `[{x, y}]` | `[]` | Fixation history (III only; batch mode typically uses image center) |

**Response**
```json
{
  "results": [
    {
      "file_id": "550e8400-e29b-41d4-a716-446655440000",
      "status": "ok",
      "original": "data:image/png;base64,...",
      "saliency": "data:image/png;base64,...",
      "width": 1024,
      "height": 768
    },
    {
      "file_id": "661f9511-f3ac-52e5-b827-557766551111",
      "status": "error",
      "error": "Image not found; please upload again"
    }
  ],
  "completed": 1,
  "failed": 1,
  "total": 2
}
```

**Error responses**
| Status code | Description |
|-------------|-------------|
| 400 | Too many file_ids (exceeds `batch_max_files`, default 20), or `device: "cuda"` requested with no GPU available |
| 422 | Invalid request body (e.g. a `file_id` is not a valid UUID, or empty list) |
| 507 | Upload storage already exceeds `upload_max_total_mb`; run cleanup before batch inference |
| 500 | Batch inference failed (model load error, etc.) |

Individual image failures are returned in `results` with `"status": "error"`; the request still returns 200 if the batch runner completes.

---

## WebSocket

### WS /ws/log

Real-time inference log stream.

**Connection** (JavaScript)
```javascript
const ws = new WebSocket('ws://localhost:8000/ws/log')
ws.onmessage = (e) => {
  const msg = JSON.parse(e.data)
  // msg.type === 'log'
  // msg.level === 'info' | 'warn' | 'error'
  // msg.text === '[Inference] Model: DeepGazeIIE...'
}
```

**Message format**
```json
{
  "type": "log",
  "level": "info",
  "text": "[Inference] Model: DeepGazeIIE, device: cpu"
}
```

Level values: `info`, `warn`, `error`

**Batch progress message** (during `POST /api/infer/batch`)
```json
{
  "type": "batch_progress",
  "current": 2,
  "total": 5,
  "file_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "running",
  "error": null
}
```

When `status` is `done`, the message also includes the per-image inference result (`saliency`, `original`, `width`, `height`, and optionally `saliency_raw`) so clients can update each card as soon as that image finishes, without waiting for the HTTP response.

`status` values: `running`, `done`, `error` (with `error` text when failed)

**Uploads changed message** (after `POST /api/upload`, `POST /api/uploads/cleanup`, or `DELETE /api/uploads/{file_id}`)
```json
{
  "type": "uploads_changed",
  "reason": "cleanup",
  "file_count": 1,
  "total_bytes": 2097152,
  "deleted_count": 2,
  "freed_bytes": 3145728
}
```

The upload directory is shared across sessions, so this message lets every connected client refresh its storage usage in real time (and surface a log when another session runs a cleanup). `reason` is one of `upload`, `delete`, `cleanup`; `deleted_count` and `freed_bytes` are present only for `cleanup`.

**Stats message** (on connect/disconnect, a recorded visit, or a completed analysis)
```json
{
  "type": "stats",
  "online": 3,
  "total_visits": 142,
  "total_analyses": 587
}
```

Lets every client live-update the topbar online/visits/analyses indicators without polling. See `GET /api/stats` for field semantics.

---

## Model Reference

| Model | Category | Features | Requires fixations | Requires pixel_per_dva |
|-------|----------|----------|:------------------:|:----------------------:|
| `I` | Spatial saliency | Lightweight, AlexNet backbone | ✗ | ✗ |
| `IIE` | Spatial saliency | High accuracy, 4-backbone ensemble | ✗ | ✗ |
| `III` | Scanpath | Predicts next fixation from fixation history | ✓ | ✗ |
| `MSDB` | Spatial saliency | Multi-scale, CLIP+DINOv2 | ✗ | ✓ |

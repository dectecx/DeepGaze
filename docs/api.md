# API Reference

## Basic Information

| Item | Value |
|------|-------|
| Base URL | `http://localhost:8000` |
| Format | JSON |
| Docs UI | `http://localhost:8000/docs` (Swagger) |
| Alternative docs | `http://localhost:8000/redoc` |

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
  "preview": "data:image/png;base64,...",
  "path": "/workspace/app/uploads/550e8400....jpg"
}
```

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
  "fixations": []
}
```

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `file_id` | string | required | ID returned by the `upload` endpoint |
| `model` | `"I" \| "IIE" \| "III" \| "MSDB"` | `"IIE"` | DeepGaze version |
| `device` | `"cpu" \| "cuda"` | `"cpu"` | Inference device |
| `resize` | int \| null | `null` | Max pixels on the long edge; null means no resize |
| `pixel_per_dva` | float | `35.0` | Pixels per degree of visual angle (required for MSDB) |
| `overlay_alpha` | float | `0.5` | Saliency overlay opacity (0–1) |
| `fixations` | `[{x, y}]` | `[]` | Fixation history (used by III model) |

**Response**
```json
{
  "original": "data:image/png;base64,...",
  "saliency": "data:image/png;base64,...",
  "width": 1024,
  "height": 768
}
```

**Error responses**
| Status code | Description |
|-------------|-------------|
| 404 | file_id not found for the corresponding image |
| 500 | Inference failed (model load error, etc.) |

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

---

## Model Reference

| Model | Category | Features | Requires fixations | Requires pixel_per_dva |
|-------|----------|----------|:------------------:|:----------------------:|
| `I` | Spatial saliency | Lightweight, AlexNet backbone | ✗ | ✗ |
| `IIE` | Spatial saliency | High accuracy, 4-backbone ensemble | ✗ | ✗ |
| `III` | Scanpath | Predicts next fixation from fixation history | ✓ | ✗ |
| `MSDB` | Spatial saliency | Multi-scale, CLIP+DINOv2 | ✗ | ✓ |

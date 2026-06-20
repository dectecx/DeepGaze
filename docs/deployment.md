# Deployment Guide

## Docker Compose (Recommended)

### CPU Mode

```bash
docker-compose up --build
```

### GPU Mode

1. Confirm [nvidia-container-toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/install-guide.html) is installed
2. Edit `docker-compose.yml` and uncomment the `deploy` block:

```yaml
deploy:
  resources:
    reservations:
      devices:
        - driver: nvidia
          count: 1
          capabilities: [gpu]
```

3. Update environment variables:

```yaml
environment:
  - DEFAULT_DEVICE=cuda
```

4. Start:

```bash
docker-compose up --build
```

---

## Environment Variables (Docker)

Set in the `environment` block of `docker-compose.yml`, or copy `app/backend/.env.example` to `app/backend/.env`:

| Variable | Default | Description |
|----------|---------|-------------|
| `DEFAULT_MODEL` | `IIE` | Default model for startup warm-up |
| `DEFAULT_DEVICE` | `cpu` | Inference device (`cpu` / `cuda`) |
| `MODEL_CACHE_SIZE` | `2` | Maximum number of cached models |
| `MAX_CONCURRENT_INFERENCES` | `1` | Max inference calls running at once (1 serializes heavy forwards) |
| `BATCH_MAX_FILES` | `20` | Max images per batch inference request |
| `UPLOAD_TTL_HOURS` | `24.0` | Auto-delete uploads older than this |
| `UPLOAD_CLEANUP_INTERVAL_SECONDS` | `3600` | Background cleanup interval |
| `UPLOAD_MAX_TOTAL_MB` | `100` | Total upload storage cap |
| `UPLOAD_MAX_FILE_MB` | `20` | Max single upload file size |
| `WS_LOG_QUEUE_MAXSIZE` | `1000` | Max queued log messages per WebSocket client |
| `WS_SEND_TIMEOUT_SECONDS` | `10.0` | Per-message WebSocket send timeout |
| `CORS_ORIGINS` | `["http://localhost:5173", ...]` | Allowed frontend origins |

See `app/backend/.env.example` for path overrides and full comments.

---

## Backend-Only Deployment (No Docker)

For servers with an existing Python environment:

```bash
# Install dependencies
pip install -r requirements.txt
pip install -r app/backend/requirements.txt
pip install -e .

# Start in production mode (multiple workers)
uvicorn app.backend.main:app \
  --host 0.0.0.0 \
  --port 8000 \
  --workers 1 \
  --no-access-log

# Note: with workers > 1, each worker has its own model cache; memory usage scales linearly
# Inference is CPU-intensive; 1 worker is usually sufficient; use GPU for higher concurrency
```

---

## Frontend Production Build

```bash
cd app/frontend
npm run build
# The dist/ directory can be deployed to any static server (Nginx, Cloudflare Pages, etc.)
```

To have the backend serve the frontend directly (single service):
1. Copy `dist/` to `app/static/`
2. Mount StaticFiles in `main.py` (mount point is reserved but not enabled)

---

## Nginx Reverse Proxy (Example)

```nginx
server {
    listen 80;
    server_name deepgaze.example.com;

    location /api/ {
        proxy_pass http://localhost:8000;
        proxy_http_version 1.1;
    }

    location /ws/ {
        proxy_pass http://localhost:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }

    location / {
        root /path/to/app/frontend/dist;
        try_files $uri $uri/ /index.html;
    }
}
```

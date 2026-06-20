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

Set in the `environment` block of `docker-compose.yml`, or use a `.env` file:

| Variable | Default | Description |
|----------|---------|-------------|
| `DEFAULT_DEVICE` | `cpu` | Inference device (cpu / cuda) |
| `MODEL_CACHE_SIZE` | `2` | Maximum number of cached models |
| `CORS_ORIGINS` | `["http://localhost:5173"]` | Allowed frontend origins |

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

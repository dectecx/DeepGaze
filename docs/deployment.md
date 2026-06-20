# 部署指南

## Docker Compose（推薦）

### CPU 模式

```bash
docker-compose up --build
```

### GPU 模式

1. 確認已安裝 [nvidia-container-toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/install-guide.html)
2. 編輯 `docker-compose.yml`，取消 `deploy` 區塊的注解：

```yaml
deploy:
  resources:
    reservations:
      devices:
        - driver: nvidia
          count: 1
          capabilities: [gpu]
```

3. 修改環境變數：

```yaml
environment:
  - DEFAULT_DEVICE=cuda
```

4. 啟動：

```bash
docker-compose up --build
```

---

## 環境變數（Docker）

在 `docker-compose.yml` 的 `environment` 區塊設定，或使用 `.env` 檔案：

| 變數 | 預設值 | 說明 |
|------|--------|------|
| `DEFAULT_DEVICE` | `cpu` | 推論裝置（cpu / cuda） |
| `MODEL_CACHE_SIZE` | `2` | 最大模型快取數量 |
| `CORS_ORIGINS` | `["http://localhost:5173"]` | 允許的前端 Origin |

---

## 純後端部署（無 Docker）

適用於已有 Python 環境的伺服器：

```bash
# 安裝依賴
pip install -r requirements.txt
pip install -r app/backend/requirements.txt
pip install -e .

# 生產模式啟動（多 worker）
uvicorn app.backend.main:app \
  --host 0.0.0.0 \
  --port 8000 \
  --workers 1 \
  --no-access-log

# 注意：workers > 1 時模型快取為各 worker 獨立，記憶體用量乘以倍數
# 推論為 CPU 密集型，通常 1 worker 即可；如需高並發請使用 GPU
```

---

## 前端生產建構

```bash
cd app/frontend
npm run build
# dist/ 目錄即可部署至任意靜態伺服器（Nginx、Cloudflare Pages 等）
```

如需讓後端直接 serve 前端（單一服務）：
1. 將 `dist/` 複製至 `app/static/`
2. 在 `main.py` 掛載 StaticFiles（已預留掛載點，未啟用）

---

## Nginx 反向代理（範例）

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

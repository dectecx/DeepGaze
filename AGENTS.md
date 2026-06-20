# AGENTS.md — AI Agent 行為指引

本文件供 Cursor、Claude、ChatGPT 等 AI Agent 參考。
閱讀本文件後，再參閱 [docs/architecture.md](docs/architecture.md) 了解系統架構。

---

## 專案概覽

**DeepGaze** 是一套視覺顯著性分析 Web 應用，以 [matthias-k/DeepGaze](https://github.com/matthias-k/DeepGaze) 為基礎，新增了：
- FastAPI 後端（REST API + WebSocket 即時 Log）
- Vue 3 前端（圖片上傳、眼動預測圖展示、眼動路徑編輯）

### 技術棧

| 層 | 技術 |
|----|------|
| 模型 | PyTorch，deepgaze_pytorch 套件 |
| 後端 | FastAPI + Pydantic v2 + uvicorn |
| 前端 | Vue 3 + TypeScript + Vite + axios |
| 部署 | Docker Compose（可選） |

---

## ★ Upstream 邊界規範（最重要）

### 禁止修改的檔案

下列檔案直接來自 upstream，**AI Agent 不得修改**：

```
deepgaze_pytorch/          ← 核心模型套件，完全唯讀
hubconf.py
setup.py
README.md
Examples.ipynb
train_deepgaze3.ipynb
figures/
```

### 正確做法

- **不要**在 `deepgaze_pytorch/` 新增任何自訂程式碼
- **不要**修改 `deepgaze_pytorch/` 任何 `.py` 檔案
- 所有對 `deepgaze_pytorch` 的呼叫，透過 `app/backend/services/inference_utils.py` 封裝
- 若要新增推論功能，在 `app/backend/services/` 實作，import `deepgaze_pytorch`

### 例外情況（極少）

若真的必須修改 upstream 檔案（例如 bug fix），在檔案頂端加上標記：
```python
# [CUSTOM MODIFICATION] reason: <說明> date: YYYY-MM-DD
```
並在 [UPSTREAM.md](UPSTREAM.md) 的「已修改的 Upstream 檔案」區塊記錄。

---

## 各層職責

### `app/backend/` — 後端（可修改）

| 模組 | 職責 | 修改規範 |
|------|------|---------|
| `main.py` | 僅 router 掛載與 app 建立 | 維持 < 30 行，業務邏輯不放這裡 |
| `core/config.py` | 環境變數與設定 | 新設定加入 Settings class |
| `core/lifespan.py` | 啟動/關閉事件 | 預熱邏輯放這裡 |
| `api/routes/` | HTTP 路由 | 每個 router 只負責：驗證請求、呼叫 service、回傳回應 |
| `schemas/` | Pydantic 請求/回應型別 | 新增欄位時同步更新前端 `api/deepgaze.ts` |
| `services/inference_utils.py` | 推論共用邏輯 | 所有 deepgaze_pytorch 呼叫集中於此 |
| `services/model_cache.py` | LRU 模型快取 | 不直接修改快取 dict，透過 `.get()` 使用 |
| `services/image_service.py` | 圖片處理 | 使用 inference_utils 的工具函式 |
| `websocket/` | WebSocket 連線管理 | `manager` 單例全域共用 |

### `app/frontend/` — 前端（可修改）

| 模組 | 職責 | 修改規範 |
|------|------|---------|
| `src/api/deepgaze.ts` | 所有 HTTP 呼叫 | 元件不應直接使用 axios，透過此模組 |
| `src/composables/useLogSocket.ts` | WebSocket 連線 | WS URL 使用動態計算，不硬編碼 |
| `src/components/` | UI 元件 | 業務邏輯移到 composable，元件保持簡潔 |
| `src/App.vue` | 主應用入口 | 狀態管理保持在此，子元件通過 props/emit |

---

## Agent 行為指引

### 新增 API 端點

1. 在 `app/backend/schemas/requests.py` 新增請求 schema
2. 在 `app/backend/schemas/responses.py` 新增回應 schema
3. 在 `app/backend/api/routes/` 新增或修改 router
4. 在 `app/backend/services/` 新增業務邏輯
5. 更新 `app/frontend/src/api/deepgaze.ts` 新增對應函式
6. 更新 [docs/api.md](docs/api.md)

### 新增模型支援

1. 等待 upstream 新增模型後，透過 `git checkout upstream/main -- deepgaze_pytorch/` 同步
2. 在 `app/backend/services/inference_utils.py` 的 `run_model()` 新增 dispatch case
3. 在 `app/backend/schemas/requests.py` 的 `model` Literal 加入新模型名稱
4. 在 `app/frontend/src/components/ModelConfig.vue` 新增選項

### 修改推論邏輯

- 所有改動在 `app/backend/services/inference_utils.py` 進行
- **不要**直接修改 `deepgaze_pytorch/` 的模型檔案
- 若需要自訂預處理/後處理，在 `image_service.py` 擴充

### WebSocket / Log 相關

- `WSLogStream` 使用 `sys.stdout = log_stream` 攔截 print
- 推論必須在 `asyncio.to_thread()` 中執行，event loop 才能同時廣播 log
- 廣播透過 `manager.broadcast()`，`manager` 為全域單例

---

## 注意事項

### 效能

- **模型快取**：`model_cache.get(model_name, device)` 是執行緒安全的，首次呼叫會下載並快取模型
- **不要每次推論重新建立模型**：應使用 `model_cache`，不要在 route handler 裡 `deepgaze_pytorch.DeepGazeX(pretrained=True)`
- **asyncio.to_thread**：所有阻塞 I/O 與模型推論必須在 thread pool 執行

### CORS

- 開發模式：`config.cors_origins` 預設允許 `http://localhost:5173`
- 生產環境：設定環境變數 `CORS_ORIGINS=["https://your-domain.com"]`

### 上傳目錄

- 預設：`app/uploads/`（相對於專案根目錄）
- 此目錄被 `.gitignore` 排除，不進版控
- Docker 部署時使用 volume 持久化

---

## 文件索引

| 文件 | 內容 |
|------|------|
| [docs/architecture.md](docs/architecture.md) | 系統架構圖、目錄結構、資料流 |
| [docs/api.md](docs/api.md) | REST + WebSocket API 參考 |
| [docs/development.md](docs/development.md) | 本地開發環境設定 |
| [docs/deployment.md](docs/deployment.md) | Docker 與生產部署 |
| [docs/upstream-sync.md](docs/upstream-sync.md) | 從 upstream 更新的 SOP |
| [UPSTREAM.md](UPSTREAM.md) | upstream 檔案清單與修改記錄 |

# 本地開發指南

## 環境需求

| 工具 | 最低版本 |
|------|---------|
| Python | 3.10+ |
| Node.js | 18+ |
| CUDA（可選）| 11.8+ |

---

## 首次設定

### 1. 建立 Python 虛擬環境

```bash
cd DeepGaze
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate
```

### 2. 安裝 Python 依賴

```bash
# 安裝 deepgaze_pytorch 模型依賴（upstream requirements）
pip install -r requirements.txt

# 安裝 web 服務依賴
pip install -r app/backend/requirements.txt

# 安裝 deepgaze_pytorch 套件本身（editable 模式）
pip install -e .
```

### 3. 下載 Centerbias 權重（可選）

```bash
# 下載 centerbias_mit1003.npy 至專案根目錄
# 不下載時模型仍可運作（使用零偏差）
curl -L -o centerbias_mit1003.npy \
  https://github.com/matthias-k/DeepGaze/releases/download/v1.0.0/centerbias_mit1003.npy
```

### 4. 安裝前端依賴

```bash
cd app/frontend
npm install
```

---

## 啟動開發伺服器

### 方法 A：一鍵啟動（Windows）

```bat
start.bat
```

### 方法 B：手動分別啟動

**後端**（終端機 1）：
```bash
cd DeepGaze
python -m app.backend.main
# 或使用 uvicorn reload：
uvicorn app.backend.main:app --host 0.0.0.0 --port 8000 --reload
```

**前端**（終端機 2）：
```bash
cd app/frontend
npm run dev
```

### 存取點

| 服務 | URL |
|------|-----|
| 前端 | http://localhost:5173 |
| 後端 API | http://localhost:8000 |
| Swagger UI | http://localhost:8000/docs |
| ReDoc | http://localhost:8000/redoc |

---

## 環境變數

在 `app/backend/.env` 建立（不強制，有預設值）：

```env
# 推論預設值
DEFAULT_MODEL=IIE
DEFAULT_DEVICE=cpu
DEFAULT_MAX_SIDE=1024
DEFAULT_PIXEL_PER_DVA=35.0

# 模型快取大小（每個模型約 1-4 GB）
MODEL_CACHE_SIZE=2

# CORS 允許的 Origin（生產環境請設定具體網域）
CORS_ORIGINS=["http://localhost:5173"]
```

---

## 專案結構說明

請參閱 [architecture.md](architecture.md)。

---

## CLI 工具

### 單張圖片推論

```bash
python predict.py --image path/to/image.jpg --model IIE --device cpu
```

### 批次推論

```bash
python predict_batch.py --input_dir samples/ --output_dir results/ --model IIE
```

---

## 常見問題

### Q：啟動後端時出現 `ImportError: No module named 'deepgaze_pytorch'`

確認已安裝套件：`pip install -e .`，或確認在專案根目錄執行。

### Q：`ModuleNotFoundError: No module named 'pydantic_settings'`

執行：`pip install -r app/backend/requirements.txt`

### Q：模型第一次推論很慢

正常現象。首次推論需要從 GitHub Releases 下載預訓練權重（數百 MB），之後會快取在本機。

### Q：`cuda_available: false` 但我有 GPU

確認已安裝對應 CUDA 版本的 PyTorch：`pip install torch torchvision --index-url https://download.pytorch.org/whl/cu121`

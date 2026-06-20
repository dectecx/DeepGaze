# Local Development Guide

## Requirements

| Tool | Minimum Version |
|------|-----------------|
| Python | 3.10+ |
| Node.js | 18+ |
| CUDA (optional) | 11.8+ |

---

## Initial Setup

### 1. Create Python Virtual Environment

```bash
cd DeepGaze
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate
```

### 2. Install Python Dependencies

```bash
# Install deepgaze_pytorch model dependencies (upstream requirements)
pip install -r requirements.txt

# Install web service dependencies
pip install -r app/backend/requirements.txt

# Install deepgaze_pytorch package itself (editable mode)
pip install -e .
```

### 3. Download Centerbias Weights (Optional)

```bash
# Download centerbias_mit1003.npy to project root
# Model still works without it (uses zero bias)
curl -L -o centerbias_mit1003.npy \
  https://github.com/matthias-k/DeepGaze/releases/download/v1.0.0/centerbias_mit1003.npy
```

### 4. Install Frontend Dependencies

```bash
cd app/frontend
npm install
```

---

## Start Development Servers

### Method A: One-Click Start (Windows)

```bat
start.bat
```

### Method B: Start Separately (Manual)

**Backend** (terminal 1):
```bash
cd DeepGaze
python -m app.backend.main
# Or use uvicorn with reload:
uvicorn app.backend.main:app --host 0.0.0.0 --port 8000 --reload
```

**Frontend** (terminal 2):
```bash
cd app/frontend
npm run dev
```

### Access Points

| Service | URL |
|---------|-----|
| Frontend | http://localhost:5173 |
| Backend API | http://localhost:8000 |
| Swagger UI | http://localhost:8000/docs |
| ReDoc | http://localhost:8000/redoc |

---

## Environment Variables

Copy the template and edit as needed:

```bash
cp app/backend/.env.example app/backend/.env
```

All variables are optional; defaults match `app/backend/core/config.py`. See `app/backend/.env.example` for the full list with descriptions.

---

## Project Structure

See [architecture.md](architecture.md).

---

## CLI Tools

### Single Image Inference

```bash
python predict.py --image path/to/image.jpg --model IIE --device cpu
```

### Batch Inference

```bash
python predict_batch.py --input_dir samples/ --output_dir results/ --model IIE
```

---

## FAQ

### Q: `ImportError: No module named 'deepgaze_pytorch'` when starting the backend

Confirm the package is installed: `pip install -e .`, or ensure you run from the project root.

### Q: `ModuleNotFoundError: No module named 'pydantic_settings'`

Run: `pip install -r app/backend/requirements.txt`

### Q: First inference is very slow

This is expected. The first inference downloads pretrained weights from GitHub Releases (hundreds of MB); they are cached locally afterward.

### Q: `cuda_available: false` but I have a GPU

Confirm you installed the PyTorch build for your CUDA version: `pip install torch torchvision --index-url https://download.pytorch.org/whl/cu121`

---

## Running Tests

```bash
pip install -r app/backend/requirements-dev.txt
python -m pytest app/backend/tests/ -v
```

Backend tests live in `app/backend/tests/` (frontend tests are managed separately under `app/frontend`). They cover pure-Python utilities (`inference_utils`, `upload_cleanup`, `image_service`) and request-schema validation, and do not require a GPU or downloaded model weights.

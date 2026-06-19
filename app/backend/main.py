"""
DeepGaze Web UI — FastAPI Backend
WebSocket 即時 Log + 推論 API + 圖片管理
"""
import asyncio
import base64
import io
import json
import os
import sys
import uuid
from pathlib import Path
from typing import Optional

import numpy as np
from PIL import Image
from scipy.ndimage import zoom
from scipy.special import logsumexp

from fastapi import FastAPI, File, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
import uvicorn

# ── 路徑設定 ─────────────────────────────────────────────
ROOT = Path(__file__).parent.parent.parent  # DeepGaze/
sys.path.insert(0, str(ROOT))

UPLOAD_DIR = ROOT / "app" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# ── FastAPI App ──────────────────────────────────────────
app = FastAPI(title="DeepGaze UI", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── WebSocket 連線管理 ────────────────────────────────────
class ConnectionManager:
    def __init__(self):
        self.active: list[WebSocket] = []

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active.append(ws)

    def disconnect(self, ws: WebSocket):
        if ws in self.active:
            self.active.remove(ws)

    async def broadcast(self, message: dict):
        dead = []
        for ws in self.active:
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)


manager = ConnectionManager()


class WSLogStream:
    """將 print 輸出轉發至所有 WebSocket 客戶端（執行緒安全）"""
    def __init__(self, level: str = "info", loop: Optional[asyncio.AbstractEventLoop] = None):
        self.level = level
        self._loop = loop

    def write(self, text: str):
        text = text.rstrip()
        if not text:
            return
        if self._loop and self._loop.is_running():
            asyncio.run_coroutine_threadsafe(
                manager.broadcast({"type": "log", "level": self.level, "text": text}),
                self._loop,
            )

    def flush(self):
        pass


# ── 工具函式 ──────────────────────────────────────────────
def _load_image(path: str) -> np.ndarray:
    return np.array(Image.open(path).convert("RGB"))


def _prepare_centerbias(image: np.ndarray) -> np.ndarray:
    h, w = image.shape[:2]
    centerbias_path = ROOT / "centerbias_mit1003.npy"
    if centerbias_path.is_file():
        template = np.load(str(centerbias_path)).astype(np.float64)
        cb = zoom(template, (h / template.shape[0], w / template.shape[1]), order=0, mode="nearest")
    else:
        cb = np.zeros((h, w), dtype=np.float64)
    cb -= logsumexp(cb)
    return cb


def _image_to_tensor(image: np.ndarray, device: str):
    import torch
    arr = image.transpose(2, 0, 1).astype(np.float32)
    return torch.from_numpy(arr[np.newaxis]).to(device)


def _cb_to_tensor(cb: np.ndarray, device: str):
    import torch
    return torch.from_numpy(cb[np.newaxis].astype(np.float32)).to(device)


def _density_to_png_b64(image: np.ndarray, log_density: np.ndarray) -> str:
    """將顯著圖疊加在原圖上，回傳 base64 PNG"""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.cm as cm

    saliency = np.exp(log_density)
    saliency = (saliency - saliency.min()) / (saliency.max() - saliency.min() + 1e-8)

    fig, ax = plt.subplots(figsize=(image.shape[1] / 100, image.shape[0] / 100), dpi=100)
    ax.imshow(image)
    ax.imshow(saliency, cmap="jet", alpha=0.5, vmin=0, vmax=1)
    ax.axis("off")
    plt.tight_layout(pad=0)

    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", pad_inches=0, dpi=100)
    plt.close(fig)
    buf.seek(0)
    return base64.b64encode(buf.read()).decode()


def _maybe_resize(image: np.ndarray, max_side: Optional[int]) -> np.ndarray:
    if max_side is None:
        return image
    h, w = image.shape[:2]
    longer = max(h, w)
    if longer <= max_side:
        return image
    scale = max_side / longer
    new_h, new_w = int(h * scale), int(w * scale)
    return np.array(Image.fromarray(image).resize((new_w, new_h), Image.LANCZOS))


# ── API 端點 ──────────────────────────────────────────────

@app.get("/api/health")
async def health():
    return {"status": "ok"}


@app.get("/api/system")
async def system_info():
    import torch
    return {
        "cuda_available": torch.cuda.is_available(),
        "cuda_device": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
        "python_version": sys.version.split()[0],
        "torch_version": torch.__version__,
    }


@app.post("/api/upload")
async def upload_image(file: UploadFile = File(...)):
    """上傳圖片，回傳 file_id 及圖片 base64 預覽"""
    file_id = str(uuid.uuid4())
    ext = Path(file.filename).suffix.lower() or ".png"
    dest = UPLOAD_DIR / f"{file_id}{ext}"
    content = await file.read()
    dest.write_bytes(content)

    image = np.array(Image.open(io.BytesIO(content)).convert("RGB"))
    h, w = image.shape[:2]

    buf = io.BytesIO()
    Image.fromarray(image).save(buf, format="PNG")
    preview_b64 = base64.b64encode(buf.getvalue()).decode()

    return {
        "file_id": file_id,
        "filename": file.filename,
        "width": w,
        "height": h,
        "preview": f"data:image/png;base64,{preview_b64}",
        "path": str(dest),
    }


def _run_inference(image_path: str, model_name: str, device: str,
                   resize: Optional[int], pixel_per_dva: float,
                   fixations: list, log_stream: "WSLogStream") -> dict:
    """在 thread pool 中執行的同步推論函式，prints 會即時廣播至 WebSocket"""
    import torch
    import deepgaze_pytorch

    orig_stdout = sys.stdout
    sys.stdout = log_stream
    try:
        image = _load_image(image_path)
        h0, w0 = image.shape[:2]
        print(f"[圖片] 原始大小：{w0}×{h0}")

        image = _maybe_resize(image, resize)
        h, w = image.shape[:2]
        if resize:
            print(f"[圖片] 縮放後：{w}×{h}")

        cb = _prepare_centerbias(image)
        img_t = _image_to_tensor(image, device)
        cb_t = _cb_to_tensor(cb, device)

        print(f"[推論] 模型：DeepGaze{model_name}，裝置：{device}")

        with torch.no_grad():
            if model_name == "I":
                model = deepgaze_pytorch.DeepGazeI(pretrained=True).to(device)
                model.eval()
                log_density = model(img_t, cb_t).squeeze().cpu().numpy()

            elif model_name == "IIE":
                model = deepgaze_pytorch.DeepGazeIIE(pretrained=True).to(device)
                model.eval()
                log_density = model(img_t, cb_t).squeeze().cpu().numpy()

            elif model_name == "III":
                model = deepgaze_pytorch.DeepGazeIII(pretrained=True).to(device)
                model.eval()
                if fixations and len(fixations) >= 1:
                    fx = np.array([f["x"] for f in fixations], dtype=np.float32)
                    fy = np.array([f["y"] for f in fixations], dtype=np.float32)
                else:
                    print("[提示] 未提供眼動歷史，使用圖片中央作為起始點")
                    fx = np.array([w / 2], dtype=np.float32)
                    fy = np.array([h / 2], dtype=np.float32)

                x_hist = torch.tensor([fx[model.included_fixations]], dtype=torch.float32).to(device)
                y_hist = torch.tensor([fy[model.included_fixations]], dtype=torch.float32).to(device)
                log_density = model(img_t, cb_t, x_hist, y_hist).squeeze().cpu().numpy()

            elif model_name == "MSDB":
                model = deepgaze_pytorch.DeepGazeMSDB(pretrained=True).to(device)
                model.eval()
                log_density = model(img_t, cb_t, pixel_per_dva=pixel_per_dva, dataset=None).squeeze().cpu().numpy()

            else:
                raise ValueError(f"未知模型：{model_name}")

        print("[完成] 推論完成，產生顯著圖中...")
        result_b64 = _density_to_png_b64(image, log_density)

        buf = io.BytesIO()
        Image.fromarray(image).save(buf, format="PNG")
        orig_b64 = base64.b64encode(buf.getvalue()).decode()

        print("[完成] 已完成，結果回傳至前端")
        return {"original": f"data:image/png;base64,{orig_b64}",
                "saliency": f"data:image/png;base64,{result_b64}",
                "width": w, "height": h}

    finally:
        sys.stdout = orig_stdout


@app.post("/api/infer")
async def infer(payload: dict):
    """
    執行 DeepGaze 推論
    payload 格式：
    {
        "file_id": "uuid",
        "model": "IIE" | "I" | "III" | "MSDB",
        "device": "cpu" | "cuda",
        "resize": null | int,
        "pixel_per_dva": 35.0,
        "fixations": [{"x": int, "y": int}, ...]   // III 專用
    }
    """
    file_id = payload.get("file_id")
    model_name = payload.get("model", "IIE")
    device = payload.get("device", "cpu")
    resize = payload.get("resize")
    pixel_per_dva = float(payload.get("pixel_per_dva", 35.0))
    fixations = payload.get("fixations", [])

    matches = list(UPLOAD_DIR.glob(f"{file_id}.*"))
    if not matches:
        return JSONResponse(status_code=404, content={"error": "找不到圖片，請重新上傳"})

    # 取得目前 event loop，讓 WSLogStream 可用 run_coroutine_threadsafe 廣播
    loop = asyncio.get_event_loop()
    log_stream = WSLogStream("info", loop=loop)

    try:
        # 在 thread pool 執行阻塞推論，event loop 保持可用以即時廣播 log
        result = await asyncio.to_thread(
            _run_inference,
            str(matches[0]), model_name, device, resize, pixel_per_dva, fixations, log_stream,
        )
        return result
    except Exception as e:
        await manager.broadcast({"type": "log", "level": "error", "text": f"[錯誤] {e}"})
        return JSONResponse(status_code=500, content={"error": str(e)})


@app.websocket("/ws/log")
async def ws_log(websocket: WebSocket):
    """WebSocket 端點：接收即時 Log"""
    await manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)

# API 文件

## 基礎資訊

| 項目 | 值 |
|------|-----|
| Base URL | `http://localhost:8000` |
| 格式 | JSON |
| 文件 UI | `http://localhost:8000/docs`（Swagger）|
| 替代文件 | `http://localhost:8000/redoc` |

---

## REST API

### GET /api/health

健康檢查。

**回應**
```json
{ "status": "ok" }
```

---

### GET /api/system

查詢系統資訊（CUDA / Python / Torch 版本）。

**回應**
```json
{
  "cuda_available": false,
  "cuda_device": null,
  "python_version": "3.11.9",
  "torch_version": "2.3.0+cpu"
}
```

---

### POST /api/upload

上傳圖片，回傳 `file_id` 供後續推論使用。

**請求**：`multipart/form-data`
| 欄位 | 類型 | 說明 |
|------|------|------|
| `file` | File | 圖片檔案（JPG / PNG / WEBP 等） |

**回應**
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

執行 DeepGaze 推論，回傳眼動預測圖。

**請求**（JSON）
```json
{
  "file_id": "550e8400-e29b-41d4-a716-446655440000",
  "model": "IIE",
  "device": "cpu",
  "resize": 1024,
  "pixel_per_dva": 35.0,
  "fixations": []
}
```

| 欄位 | 類型 | 預設 | 說明 |
|------|------|------|------|
| `file_id` | string | 必填 | `upload` 端點回傳的 ID |
| `model` | `"I" \| "IIE" \| "III" \| "MSDB"` | `"IIE"` | DeepGaze 版本 |
| `device` | `"cpu" \| "cuda"` | `"cpu"` | 推論裝置 |
| `resize` | int \| null | `null` | 長邊最大像素，null 不縮放 |
| `pixel_per_dva` | float | `35.0` | 每視角度像素（MSDB 必填） |
| `fixations` | `[{x, y}]` | `[]` | 眼動歷史（III 模型使用） |

**回應**
```json
{
  "original": "data:image/png;base64,...",
  "saliency": "data:image/png;base64,...",
  "width": 1024,
  "height": 768
}
```

**錯誤回應**
| 狀態碼 | 說明 |
|--------|------|
| 404 | file_id 找不到對應圖片 |
| 500 | 推論失敗（模型載入錯誤等） |

---

## WebSocket

### WS /ws/log

即時推論 Log 串流。

**連線方式**（JavaScript）
```javascript
const ws = new WebSocket('ws://localhost:8000/ws/log')
ws.onmessage = (e) => {
  const msg = JSON.parse(e.data)
  // msg.type === 'log'
  // msg.level === 'info' | 'warn' | 'error'
  // msg.text === '[推論] 模型：DeepGazeIIE...'
}
```

**訊息格式**
```json
{
  "type": "log",
  "level": "info",
  "text": "[推論] 模型：DeepGazeIIE，裝置：cpu"
}
```

Level 值：`info`、`warn`、`error`

---

## 模型說明

| 模型 | 類別 | 特點 | 需要 fixations | 需要 pixel_per_dva |
|------|------|------|:---:|:---:|
| `I` | 空間顯著性 | 輕量，AlexNet 骨幹 | ✗ | ✗ |
| `IIE` | 空間顯著性 | 高精度，4 骨幹集成 | ✗ | ✗ |
| `III` | 掃視路徑 | 依賴眼動歷史預測下一注視點 | ✓ | ✗ |
| `MSDB` | 空間顯著性 | 多尺度，CLIP+DINOv2 | ✗ | ✓ |

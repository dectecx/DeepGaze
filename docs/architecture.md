# 系統架構

## 整體架構圖

```mermaid
flowchart TD
    subgraph upstreamZone [UPSTREAM — 禁止手動修改]
        DG[deepgaze_pytorch/\nDeepGaze I/IIE/III/MSDB 模型]
        HUB[hubconf.py]
        SETUP[setup.py]
    end

    subgraph cliZone [CUSTOM — CLI 工具]
        PREDICT[predict.py]
        PREDICTB[predict_batch.py]
    end

    subgraph backendZone [CUSTOM — app/backend]
        MAIN[main.py\n入口點 < 30 行]
        subgraph coreGroup [core/]
            CFG[config.py\npydantic-settings]
            LIFE[lifespan.py\n模型暖機]
        end
        subgraph apiGroup [api/routes/]
            RH[health.py]
            RI[images.py]
            RInf[inference.py]
        end
        subgraph svcGroup [services/]
            IU[inference_utils.py\n共用推論工具]
            MC[model_cache.py\nLRU 快取]
            IS[image_service.py\n圖片處理]
        end
        subgraph wsGroup [websocket/]
            WM[manager.py\n連線池]
            WL[log_stream.py\nWSLogStream]
        end
        SCH[schemas/\nrequests.py\nresponses.py]
    end

    subgraph frontendZone [CUSTOM — app/frontend]
        VUE[App.vue\n主入口]
        APILAYER[api/deepgaze.ts\n統一 HTTP 層]
        COMPS[components/\nImageCanvas\nModelConfig\nLogViewer]
        SOCK[composables/useLogSocket.ts]
    end

    DG -->|import| IU
    DG -->|import| PREDICT
    DG -->|import| PREDICTB
    IU --> IS
    IU --> MC
    MC --> RInf
    IS --> RInf
    IS --> RI
    CFG --> MC
    CFG --> IS
    CFG --> RInf
    LIFE --> MC
    SCH --> RH
    SCH --> RI
    SCH --> RInf
    RH --> MAIN
    RI --> MAIN
    RInf --> MAIN
    WM --> WL
    WL --> MAIN
    APILAYER -->|REST /api| RH
    APILAYER -->|REST /api| RI
    APILAYER -->|REST /api| RInf
    SOCK -->|WS /ws/log| WL
    VUE --> APILAYER
    VUE --> SOCK
    VUE --> COMPS
```

## 目錄結構

```
DeepGaze/
├── deepgaze_pytorch/          [UPSTREAM] 核心模型套件
├── app/
│   ├── backend/
│   │   ├── main.py            入口點（< 30 行，僅 router 掛載）
│   │   ├── core/
│   │   │   ├── config.py      pydantic-settings 設定
│   │   │   └── lifespan.py    啟動/關閉事件
│   │   ├── api/
│   │   │   ├── deps.py        依賴注入
│   │   │   └── routes/
│   │   │       ├── health.py  GET /api/health, GET /api/system
│   │   │       ├── images.py  POST /api/upload
│   │   │       └── inference.py POST /api/infer
│   │   ├── schemas/
│   │   │   ├── requests.py    InferRequest (Pydantic v2)
│   │   │   └── responses.py   UploadResponse, InferResponse
│   │   ├── services/
│   │   │   ├── inference_utils.py  共用推論邏輯（load/centerbias/run_model）
│   │   │   ├── model_cache.py      LRU 模型快取
│   │   │   └── image_service.py    圖片儲存與處理
│   │   └── websocket/
│   │       ├── manager.py     ConnectionManager 單例
│   │       └── log_stream.py  WSLogStream + WS 路由
│   └── frontend/
│       └── src/
│           ├── api/
│           │   └── deepgaze.ts  統一 HTTP API 層
│           ├── composables/
│           │   └── useLogSocket.ts  WS 連線
│           └── components/
│               ├── ImageCanvas.vue
│               ├── ModelConfig.vue
│               └── LogViewer.vue
└── docs/                      技術文件（本目錄）
```

## 推論資料流

```
用戶上傳圖片
    → POST /api/upload
    → image_service.save_upload()  儲存至 app/uploads/
    → 回傳 file_id + preview base64

用戶點擊「開始分析」
    → POST /api/infer { file_id, model, device, ... }
    → model_cache.get(model, device)  取得快取模型（首次載入）
    → asyncio.to_thread(_run)  在執行緒池執行推論
        → inference_utils.load_image()
        → inference_utils.prepare_centerbias()
        → 模型前向傳播 → log_density
        → inference_utils.density_to_png_b64()  眼動預測圖疊加
    → 回傳 { original, saliency, width, height }
    → 推論 print() 透過 WSLogStream → WebSocket → 前端 LogViewer
```

## 模型快取策略

`model_cache.py` 實作 LRU（最近最少使用）快取：
- Key：`(model_name, device)` 組合
- 預設容量：2 個模型實例（可由 `MODEL_CACHE_SIZE` 環境變數調整）
- 淘汰策略：新模型載入時，若快取滿則淘汰最久未使用者
- 執行緒安全：使用 `threading.Lock`，模型載入在鎖外執行以避免阻塞

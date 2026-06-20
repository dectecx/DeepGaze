# System Architecture

## Overall Architecture Diagram

```mermaid
flowchart TD
    subgraph upstreamZone [UPSTREAM — Do not modify manually]
        DG[deepgaze_pytorch/\nDeepGaze I/IIE/III/MSDB models]
        HUB[hubconf.py]
        SETUP[setup.py]
    end

    subgraph cliZone [CUSTOM — CLI tools]
        PREDICT[predict.py]
        PREDICTB[predict_batch.py]
    end

    subgraph backendZone [CUSTOM — app/backend]
        MAIN[main.py\nEntry point < 30 lines]
        subgraph coreGroup [core/]
            CFG[config.py\npydantic-settings]
            LIFE[lifespan.py\nModel warm-up + cleanup loop]
            LOGC[logging_config.py\nWebSocket log handler]
        end
        subgraph apiGroup [api/routes/]
            RH[health.py]
            RI[images.py]
            RInf[inference.py]
        end
        subgraph svcGroup [services/]
            IU[inference_utils.py\nShared inference utilities]
            MC[model_cache.py\nLRU cache]
            IS[image_service.py\nImage processing]
            UCL[upload_cleanup.py\nTTL / size-cap cleanup]
        end
        subgraph wsGroup [websocket/]
            WM[manager.py\nConnection pool]
            WL[log_stream.py\n/ws/log endpoint]
        end
        SCH[schemas/\nrequests.py\nresponses.py]
    end

    subgraph frontendZone [CUSTOM — app/frontend]
        VUE[App.vue\nMain entry]
        APILAYER[api/deepgaze.ts\nUnified HTTP layer]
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
    LIFE --> UCL
    LIFE --> LOGC
    UCL --> RI
    UCL --> RInf
    LOGC -->|broadcast logs| WM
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

## Directory Structure

```
DeepGaze/
├── deepgaze_pytorch/          [UPSTREAM] Core model package
├── app/
│   ├── backend/
│   │   ├── main.py            Entry point (< 30 lines, router mounting only)
│   │   ├── core/
│   │   │   ├── config.py         pydantic-settings configuration
│   │   │   ├── logging_config.py logging + WebSocket broadcast handler
│   │   │   └── lifespan.py       Startup/shutdown events
│   │   ├── api/
│   │   │   ├── deps.py        Dependency injection
│   │   │   └── routes/
│   │   │       ├── health.py  GET /api/health, /api/system, /api/models
│   │   │       ├── images.py  POST /api/upload, GET /api/uploads/status, POST /api/uploads/cleanup
│   │   │       └── inference.py POST /api/infer, /api/infer/batch
│   │   ├── schemas/
│   │   │   ├── requests.py    InferRequest / BatchInferRequest (Pydantic v2; file_id validated as UUID)
│   │   │   └── responses.py   UploadResponse, InferResponse, ErrorResponse, ...
│   │   ├── services/
│   │   │   ├── inference_utils.py  Shared inference logic (load/centerbias/run_model)
│   │   │   ├── model_cache.py      LRU model cache
│   │   │   ├── image_service.py    Image storage and processing
│   │   │   └── upload_cleanup.py   Upload TTL / size-cap cleanup
│   │   ├── websocket/
│   │   │   ├── manager.py     ConnectionManager singleton
│   │   │   └── log_stream.py  /ws/log WebSocket route
│   │   └── tests/            pytest suite (backend only)
│   └── frontend/
│       └── src/
│           ├── api/
│           │   └── deepgaze.ts  Unified HTTP API layer
│           ├── composables/
│           │   └── useLogSocket.ts  WS connection
│           └── components/
│               ├── ImageCanvas.vue
│               ├── ModelConfig.vue
│               ├── LogViewer.vue
│               ├── InferenceHistory.vue
│               ├── BatchResultsGrid.vue
│               └── UploadStoragePanel.vue
└── docs/                      Technical documentation (this directory)
```

## Inference Data Flow

```
User uploads image
    → POST /api/upload
    → image_service.save_upload()  Save to app/uploads/
    → Return file_id + preview base64

User clicks "Start Analysis"
    → POST /api/infer { file_id, model, device, ... }
    → model_cache.get(model, device)  Get cached model (load on first use)
    → asyncio.to_thread(_run)  Run inference in thread pool
        → inference_utils.load_image()
        → inference_utils.prepare_centerbias()
        → Model forward pass → log_density
        → inference_utils.density_to_png_b64()  Saliency map overlay
    → Return { original, saliency, width, height }
    → Inference logging (dg.* loggers) → WebSocketLogHandler → WebSocket → frontend LogViewer
```

## Model Cache Strategy

`model_cache.py` implements an LRU (Least Recently Used) cache:
- Key: `(model_name, device)` tuple
- Default capacity: 2 model instances (adjustable via `MODEL_CACHE_SIZE` env var)
- Eviction policy: when cache is full, evict the least recently used entry on new model load
- Thread safety: uses `threading.Lock`; model loading happens outside the lock to avoid blocking

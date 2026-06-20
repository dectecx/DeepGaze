# Upstream 來源說明

本專案 fork 自 [matthias-k/DeepGaze](https://github.com/matthias-k/DeepGaze)（PyTorch DeepGaze 模型實作）。

---

## 屬於 Upstream 的檔案（禁止手動修改）

下列檔案直接來自 upstream，不應手動修改。如需更新，請使用下方 SOP 從 upstream 同步。

| 路徑 | 說明 |
|------|------|
| `deepgaze_pytorch/` | 核心模型套件（DeepGaze I/IIE/III/MSDB） |
| `hubconf.py` | PyTorch Hub 入口 |
| `setup.py` | 套件安裝設定 |
| `README.md` | 英文官方說明文件 |
| `Examples.ipynb` | 官方使用範例 Notebook |
| `train_deepgaze3.ipynb` | DeepGaze III 訓練 Notebook |
| `figures/` | README 圖片資源 |

---

## 我們自行新增的檔案（CUSTOM）

| 路徑 | 說明 |
|------|------|
| `app/` | Web 應用（FastAPI 後端 + Vue 3 前端） |
| `predict.py` | 單張圖片 CLI 推論工具 |
| `predict_batch.py` | 批次圖片 CLI 推論工具 |
| `README_ZH.md` | 繁體中文使用說明 |
| `start.bat` | Windows 一鍵啟動腳本 |
| `docker-compose.yml` | 容器化部署 |
| `Dockerfile.backend` | 後端 Docker 映像 |
| `AGENTS.md` | AI Agent 行為指引 |
| `UPSTREAM.md` | 本檔案 |
| `docs/` | 專案技術文件 |
| `.cursor/rules/` | Cursor IDE 規則 |

---

## 從 Upstream 同步的 SOP

```bash
# 1. 確認目前狀態
git remote -v   # 應看到 upstream https://github.com/matthias-k/DeepGaze

# 2. 拉取 upstream 最新變更
git fetch upstream

# 3. 比較差異（確認有哪些更新）
git diff upstream/main -- deepgaze_pytorch/
git diff upstream/main -- hubconf.py setup.py

# 4. 選擇性更新特定目錄（最安全）
git checkout upstream/main -- deepgaze_pytorch/

# 5. 或合併整個 upstream（謹慎）
git merge upstream/main --allow-unrelated-histories
```

詳細說明請參閱 [docs/upstream-sync.md](docs/upstream-sync.md)。

---

## 必須修改 Upstream 檔案的情況

極少數情況下如需修改 upstream 檔案，請：

1. 在檔案頂端加上標記：
   ```python
   # [CUSTOM MODIFICATION] reason: <說明> date: YYYY-MM-DD
   ```
2. 在此檔案的「已修改的 Upstream 檔案」區塊記錄

---

## 已修改的 Upstream 檔案

> 目前無任何修改。`deepgaze_pytorch/` 與 upstream/main 完全一致（最後驗證：2026-06-20）。

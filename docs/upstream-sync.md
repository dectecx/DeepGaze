# Upstream 同步 SOP

本專案基於 [matthias-k/DeepGaze](https://github.com/matthias-k/DeepGaze)。  
`deepgaze_pytorch/` 等 upstream 檔案**禁止手動修改**，只能透過本 SOP 從 upstream 同步。

---

## 快速同步（僅更新模型套件）

```bash
# 1. 確認 remote 已設定
git remote -v
# 應看到：upstream  https://github.com/matthias-k/DeepGaze (fetch)

# 若未設定：
git remote add upstream https://github.com/matthias-k/DeepGaze

# 2. 拉取 upstream 最新變更
git fetch upstream

# 3. 查看 deepgaze_pytorch/ 有哪些改動
git diff upstream/main -- deepgaze_pytorch/

# 4. 若確認無衝突，更新 deepgaze_pytorch/
git checkout upstream/main -- deepgaze_pytorch/

# 5. 同步其他 upstream 檔案（視需要）
git checkout upstream/main -- hubconf.py setup.py README.md

# 6. 提交
git add deepgaze_pytorch/ hubconf.py
git commit -m "chore: sync deepgaze_pytorch from upstream ($(date +%Y-%m-%d))"
```

---

## 完整差異檢查

```bash
# 比較所有 upstream 相關檔案
git fetch upstream
git diff upstream/main -- deepgaze_pytorch/ hubconf.py setup.py README.md Examples.ipynb train_deepgaze3.ipynb figures/
```

---

## 確認我們的自訂檔案不受影響

下列檔案不會被 upstream sync 覆蓋（不在 upstream 中）：

- `app/`（整個 web 應用）
- `predict.py`、`predict_batch.py`
- `README_ZH.md`、`AGENTS.md`、`UPSTREAM.md`
- `start.bat`、`docker-compose.yml`、`Dockerfile.backend`
- `docs/`、`.cursor/rules/`

---

## 若 upstream 改動與我們的修改衝突

```bash
# 使用 3-way merge（謹慎）
git merge upstream/main --allow-unrelated-histories

# 或僅合併特定目錄
git checkout upstream/main -- deepgaze_pytorch/
# 手動解決衝突後 git add / git commit
```

---

## 版本追蹤

| 日期 | 同步的 upstream commit | 備註 |
|------|------------------------|------|
| 2026-06-20 | 初始建立，deepgaze_pytorch/ 與 upstream/main 一致 | 無修改 |

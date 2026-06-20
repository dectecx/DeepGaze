# DeepGaze 視覺顯著性預測工具 — 繁體中文說明

> 原始專案：[matthias-k/DeepGaze](https://github.com/matthias-k/DeepGaze)
> 本文件說明如何用**你自己的圖片**執行預測，並解釋各模型的原理。

---

## 目錄

1. [快速開始](#快速開始)
2. [環境安裝](#環境安裝)
3. [單張圖片預測](#單張圖片預測)
4. [批次圖片預測](#批次圖片預測)
5. [模型選擇說明](#模型選擇說明)
6. [Centerbias 說明](#centerbias-說明)
7. [功能原理](#功能原理)
8. [常見問題](#常見問題)
9. [引用文獻](#引用文獻)

---

## 快速開始

```bash
# 1. 安裝依賴套件
pip install -r requirements.txt

# 2. 安裝 DeepGaze 本體
pip install -e .

# 3. 對你的圖片執行預測（首次會自動下載模型權重）
python predict.py your_image.jpg
```

結果會在同目錄產生 `your_image_saliency.png`，包含原圖與眼動預測圖疊加的對比。

---

## 環境安裝

### 系統需求

| 項目 | 最低需求 |
|------|---------|
| Python | 3.8 以上 |
| CUDA（選用） | 11.1 以上（有 GPU 可大幅加速） |
| RAM | 8 GB 以上（模型較大） |
| 磁碟空間 | 依模型：IIE ~900 MB、III ~300 MB、MSDB ~1.5 GB |

### 安裝步驟

```bash
# 建議使用虛擬環境
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # Linux / macOS

pip install -r requirements.txt
pip install -e .
```

---

## 單張圖片預測

### 基本用法

```bash
python predict.py <圖片路徑> [選項]
```

### 常用範例

**1. 使用預設模型（DeepGazeIIE）預測**

```bash
python predict.py photo.jpg
```

**2. 指定輸出路徑**

```bash
python predict.py photo.jpg --output result.png
```

**3. 使用 GPU 加速**

```bash
python predict.py photo.jpg --device cuda
```

**4. 縮放大圖（建議長邊不超過 1024px 以節省記憶體）**

```bash
python predict.py large_photo.jpg --resize 1024
```

**5. 使用 DeepGaze MSDB（最新最準確模型）**

```bash
python predict.py photo.jpg --model MSDB --pixel-per-dva 35
```

**6. 使用 DeepGaze III（需提供掃視歷史）**

```bash
python predict.py photo.jpg --model III \
  --fixation-x "512,300,500,200,700" \
  --fixation-y "384,300,100,400,200"
```

*若未提供掃視歷史，會自動使用預設示範路徑。*

### 所有參數說明

| 參數 | 簡寫 | 預設值 | 說明 |
|------|------|--------|------|
| `image` | — | 必填 | 輸入圖片路徑 |
| `--model` | `-m` | `IIE` | 模型選擇：`I`、`IIE`、`III`、`MSDB` |
| `--centerbias` | `-c` | 自動（均勻） | centerbias_mit1003.npy 路徑 |
| `--output` | `-o` | 自動命名 | 輸出圖片路徑 |
| `--device` | `-d` | 自動偵測 | `cuda` 或 `cpu` |
| `--resize` | — | 不縮放 | 長邊最大像素數 |
| `--pixel-per-dva` | — | `35.0` | MSDB 專用：每視角度像素數 |
| `--fixation-x` | — | 自動 | III 專用：X 掃視歷史（逗號分隔） |
| `--fixation-y` | — | 自動 | III 專用：Y 掃視歷史（逗號分隔） |

---

## 批次圖片預測

一次處理一整個資料夾的圖片：

```bash
python predict_batch.py <圖片資料夾> [選項]
```

### 範例

```bash
# 處理 sample_images/ 資料夾內所有圖片，結果存至 sample_images/saliency_output/
python predict_batch.py sample_images/

# 使用 MSDB 模型並指定輸出資料夾
python predict_batch.py my_photos/ --model MSDB --output-dir results/

# GPU 加速 + 縮放至 1024px
python predict_batch.py my_photos/ --device cuda --resize 1024
```

### 批次工具參數

| 參數 | 簡寫 | 預設值 | 說明 |
|------|------|--------|------|
| `input_dir` | — | 必填 | 輸入資料夾 |
| `--output-dir` | `-o` | `input_dir/saliency_output` | 輸出資料夾 |
| `--model` | `-m` | `IIE` | 模型選擇：`I`、`IIE`、`MSDB` |
| `--centerbias` | `-c` | 均勻 | centerbias_mit1003.npy 路徑 |
| `--device` | `-d` | 自動 | `cuda` 或 `cpu` |
| `--resize` | — | 不縮放 | 長邊最大像素數 |
| `--pixel-per-dva` | — | `35.0` | MSDB 專用 |

---

## 模型選擇說明

| 模型 | 類型 | 特徵提取器 | 優點 | 適用情境 |
|------|------|-----------|------|---------|
| **DeepGaze I** | 空間顯著性 | AlexNet | 輕量、速度快 | 快速原型測試 |
| **DeepGaze IIE** | 空間顯著性 | ResNeXt + DenseNet + EfficientNet + ShapeNet 四骨幹融合 | 精準度高、無需掃視歷史 | **通用推薦選擇** |
| **DeepGaze III** | 掃視路徑 | DenseNet201 | 可模擬人類連續眼動 | 需要時序預測（下一個注視點） |
| **DeepGaze MSDB** | 空間顯著性 | CLIP ResNet50x64 + DINOv2 ViT-B/14 | 最新 ICCV 2025 成果，多尺度處理 | 最高精準度需求 |

---

## Centerbias 說明

**Centerbias（中央偏差）** 是一個預先計算好的對數機率密度圖，用來校正人類看圖時天生傾向注視影像中央的偏好行為。

### 取得方式

```bash
# 下載 MIT1003 centerbias 檔案
curl -L -o centerbias_mit1003.npy \
  https://github.com/matthias-k/DeepGaze/releases/download/v1.0.0/centerbias_mit1003.npy
```

### 使用方式

```bash
python predict.py photo.jpg --centerbias centerbias_mit1003.npy
```

### 不使用 centerbias

若未提供，工具會自動使用**均勻分佈**（代表不施加中央偏差）。
這對於非標準顯示條件的圖片通常是合理選擇。

---

## 功能原理

### 核心概念：視覺顯著性（Visual Saliency）

視覺顯著性預測的目標是：**給定一張靜態圖片，預測人類在自由觀看時會注視哪些區域**。

模型輸出是一張與輸入圖片同尺寸的**對數機率密度圖（log-density map）**，數值越高代表該位置被注視的機率越大。

---

### DeepGaze IIE 架構原理

```
輸入圖片
    │
    ▼
┌─────────────────────────────────────────────┐
│  特徵提取（4 個骨幹網路並行）                  │
│                                             │
│  ① ShapeNetC (ResNet)  → 2048 channel      │
│  ② EfficientNet-B5     → 2416 channel      │
│  ③ DenseNet-201        → 2048 channel      │
│  ④ ResNeXt-50          → 2560 channel      │
└─────────────────────────────────────────────┘
    │  （每個骨幹提取深層語意特徵）
    ▼
┌─────────────────────────────────────────────┐
│  Readout Network（讀出網路）                  │
│  LayerNorm → Conv 1×1 → Softplus（×3層）    │
│  將高維特徵壓縮為 1 個顯著性通道              │
└─────────────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────────────┐
│  Finalizer（最終化器）                        │
│  ① 高斯模糊（可學習 σ）→ 模擬視網膜點擴散     │
│  ② 與 centerbias 相加                       │
│  ③ Log-softmax → 正規化為機率密度            │
└─────────────────────────────────────────────┘
    │
    ▼
  輸出：對數機率密度圖（H × W）
```

**混合模型（Mixture Model）**：IIE 實際上是 4 個骨幹 × 30 個模型的**集成融合**，透過交叉驗證確保泛化能力。

---

### DeepGaze III 掃視路徑原理

DeepGaze III 解決的問題：**下一個注視點在哪裡？**
模型不只看圖片，還要考慮**已知的掃視歷史**（之前看過哪些地方）。

```
輸入圖片                    掃視歷史 (x₁,y₁)...(xₙ,yₙ)
    │                              │
    ▼                              ▼
特徵提取                    Scanpath Encoding
(DenseNet-201)              （將座標轉換為空間特徵圖）
    │                              │
    └──────────── 融合 ─────────────┘
                   │
                   ▼
            Fixation Selection Network
            （決定下一個注視位置的偏好）
                   │
                   ▼
            對數機率密度圖（H × W）
```

**直覺理解**：模型學習到「剛看完左側後，通常會往右看」這類的注視轉移模式。

---

### DeepGaze MSDB 多尺度原理

MSDB（Multi-Scale Dataset Bias）是 2025 年 ICCV 論文的成果，解決了一個核心問題：
**不同資料集收集條件（螢幕大小、觀看距離）不同，如何訓練出能泛化的模型？**

```
輸入圖片
    │
    ▼ (縮放至 5 種不同解析度)
[128px, 256px, 512px, 768px, 1024px]
    │
    ▼ (對每個尺度提取特徵)
CLIP ResNet50x64  ←── 語意理解（「這是一隻貓」）
DINOv2 ViT-B/14   ←── 細節紋理（「毛皮有條紋」）
    │
    ▼ (多尺度特徵融合)
Readout Network
    │
    ▼
┌──────────────────────────────┐
│  Dataset Bias 校正            │
│  - 已知資料集：使用專用參數     │
│  - 未知資料集：使用平均參數     │
└──────────────────────────────┘
    │
    ▼
對數機率密度圖
```

**pixel_per_dva 的重要性**：
> DVA = Degree of Visual Angle（視角度）
>
> 不同設定下人眼感知的「一度視角」覆蓋不同像素數。
> 例如 MIT1003 資料集是以距離螢幕 75 cm、1024×768 螢幕收集，約等於 35 pixels/DVA。
> 你自己的照片若以不同設備拍攝或展示，應調整此參數。

---

### 關鍵技術：Gaussian Finalizer

所有模型的最後一步都使用 **Gaussian Finalizer**：

1. **可學習的高斯模糊**（`σ` 是訓練出來的，約 8px）
   - 模擬人眼視網膜的點擴散函數（PSF）
   - 讓預測結果更自然、不那麼尖銳
2. **加入 centerbias**：修正人類「習慣看圖片中央」的偏差
3. **log-softmax 正規化**：確保所有位置的機率總和為 1

---

## 常見問題

**Q：第一次執行很慢是正常的嗎？**
> A：是的，首次執行會自動從 GitHub Releases 下載預訓練權重（300 MB ～ 1.5 GB），之後會快取在 `~/.cache/torch/hub/checkpoints/`。

**Q：記憶體不足怎麼辦？**
> A：使用 `--resize 512` 或 `--resize 768` 縮小輸入圖片。DeepGazeIIE 的 4 個骨幹同時運作，非常耗記憶體。

**Q：沒有 GPU 可以用嗎？**
> A：可以，加上 `--device cpu` 即可，但速度會慢 10-50 倍。建議使用 DeepGazeI 或 DeepGazeIIE。

**Q：輸出的眼動預測圖為什麼集中在中央？**
> A：這是正常現象。模型是在人類眼動資料上訓練的，而人類確實習慣先看圖片中央（中央偏差）。

**Q：pixel_per_dva 要填多少？**
> A：若你不確定拍攝/展示條件，使用預設值 `35.0`（對應 MIT1003 標準條件）通常已夠用。若圖片是以特定距離展示給受測者看，可用以下公式計算：
> ```
> pixel_per_dva = (螢幕解析度水平 / 螢幕實體寬度cm) × (2 × 觀看距離cm × tan(π/360)) × 100
> ```

---

## 引用文獻

若你在研究中使用這些模型，請引用對應論文：

- **DeepGaze I**: Kümmerer et al. (2015). *Deep Gaze I: Boosting Saliency Prediction with Feature Maps Trained on ImageNet.* ICLR Workshop.
- **DeepGaze IIE**: Linardos et al. (2021). *Calibrated prediction in and out-of-domain for state-of-the-art saliency modeling.* arXiv:2105.12441.
- **DeepGaze III**: Kümmerer et al. (2022). *DeepGaze III: Modeling free-viewing human scanpaths with deep learning.* Journal of Vision.
- **DeepGaze MSDB**: Kümmerer et al. (2025). *Modeling Saliency Dataset Bias.* ICCV 2025.

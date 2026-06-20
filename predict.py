"""
DeepGaze 自訂圖片預測工具
支援 DeepGazeIIE、DeepGazeIII、DeepGazeMSDB 三種模型
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image
from scipy.ndimage import zoom
from scipy.special import logsumexp
import torch
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.cm as cm


# ── 工具函式 ────────────────────────────────────────────────────────────────

def load_image(image_path: str) -> np.ndarray:
    """載入圖片並轉換為 RGB numpy array (H, W, 3), uint8"""
    img = Image.open(image_path).convert('RGB')
    return np.array(img)


def prepare_centerbias(image: np.ndarray, centerbias_path: str | None) -> np.ndarray:
    """
    準備 centerbias（中央偏差）對數密度圖。
    若提供 .npy 檔案則使用之，否則產生均勻分佈（所有位置等機率）。
    """
    h, w = image.shape[:2]
    if centerbias_path and os.path.isfile(centerbias_path):
        template = np.load(centerbias_path).astype(np.float64)
        centerbias = zoom(
            template,
            (h / template.shape[0], w / template.shape[1]),
            order=0,
            mode='nearest'
        )
    else:
        centerbias = np.zeros((h, w), dtype=np.float64)

    centerbias -= logsumexp(centerbias)
    return centerbias


def image_to_tensor(image: np.ndarray, device: str) -> torch.Tensor:
    """將 (H, W, 3) uint8 numpy array 轉換為 (1, 3, H, W) float tensor"""
    arr = image.transpose(2, 0, 1).astype(np.float32)
    return torch.from_numpy(arr[np.newaxis]).to(device)


def centerbias_to_tensor(centerbias: np.ndarray, device: str) -> torch.Tensor:
    """將 (H, W) centerbias 轉換為 (1, H, W) tensor"""
    return torch.from_numpy(centerbias[np.newaxis].astype(np.float32)).to(device)


def save_result(
    image: np.ndarray,
    log_density: np.ndarray,
    output_path: str,
    fixation_history_x: np.ndarray | None = None,
    fixation_history_y: np.ndarray | None = None,
):
    """儲存原圖與眼動預測圖對比結果。"""
    saliency_map = np.exp(log_density)
    saliency_map /= saliency_map.max() + 1e-8  # 正規化到 [0, 1]

    has_fixations = (
        fixation_history_x is not None
        and fixation_history_y is not None
        and len(fixation_history_x) > 0
    )

    ncols = 3 if has_fixations else 2
    fig, axs = plt.subplots(1, ncols, figsize=(6 * ncols, 5))

    axs[0].imshow(image)
    axs[0].set_title('原始圖片', fontproperties='Microsoft JhengHei' if sys.platform == 'win32' else None)
    axs[0].axis('off')

    axs[1].imshow(image)
    axs[1].imshow(saliency_map, cmap='jet', alpha=0.5)
    axs[1].set_title('眼動預測圖疊加', fontproperties='Microsoft JhengHei' if sys.platform == 'win32' else None)
    axs[1].axis('off')

    if has_fixations:
        axs[2].imshow(image)
        axs[2].plot(fixation_history_x, fixation_history_y, 'o-', color='white', linewidth=1.5, markersize=5)
        axs[2].scatter(fixation_history_x[-1], fixation_history_y[-1], s=150, color='yellow', zorder=10)
        axs[2].set_title('掃視路徑', fontproperties='Microsoft JhengHei' if sys.platform == 'win32' else None)
        axs[2].axis('off')

    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close(fig)
    print(f'[完成] 結果已儲存至：{output_path}')


# ── 模型預測函式 ───────────────────────────────────────────────────────────

def run_deepgaze2e(image: np.ndarray, centerbias: np.ndarray, device: str) -> np.ndarray:
    """執行 DeepGazeIIE（空間顯著性模型）推論"""
    import deepgaze_pytorch
    print('[載入] DeepGazeIIE 模型（首次執行會下載約 900 MB 權重）...')
    model = deepgaze_pytorch.DeepGazeIIE(pretrained=True).to(device)
    model.eval()

    img_t = image_to_tensor(image, device)
    cb_t = centerbias_to_tensor(centerbias, device)

    with torch.no_grad():
        log_density = model(img_t, cb_t)

    return log_density.squeeze().cpu().numpy()


def run_deepgaze3(
    image: np.ndarray,
    centerbias: np.ndarray,
    device: str,
    fixation_history_x: np.ndarray,
    fixation_history_y: np.ndarray,
) -> np.ndarray:
    """執行 DeepGazeIII（掃視路徑模型）推論"""
    import deepgaze_pytorch
    print('[載入] DeepGazeIII 模型（首次執行會下載約 300 MB 權重）...')
    model = deepgaze_pytorch.DeepGazeIII(pretrained=True).to(device)
    model.eval()

    img_t = image_to_tensor(image, device)
    cb_t = centerbias_to_tensor(centerbias, device)
    x_hist = torch.tensor([fixation_history_x[model.included_fixations]], dtype=torch.float32).to(device)
    y_hist = torch.tensor([fixation_history_y[model.included_fixations]], dtype=torch.float32).to(device)

    with torch.no_grad():
        log_density = model(img_t, cb_t, x_hist, y_hist)

    return log_density.squeeze().cpu().numpy()


def run_deepgaze_msdb(
    image: np.ndarray,
    centerbias: np.ndarray,
    device: str,
    pixel_per_dva: float,
) -> np.ndarray:
    """執行 DeepGazeMSDB（多尺度資料集偏差模型）推論"""
    import deepgaze_pytorch
    print('[載入] DeepGazeMSDB 模型（首次執行會下載約 1.5 GB 權重）...')
    model = deepgaze_pytorch.DeepGazeMSDB(pretrained=True).to(device)
    model.eval()

    img_t = image_to_tensor(image, device)
    cb_t = centerbias_to_tensor(centerbias, device)

    with torch.no_grad():
        log_density = model(img_t, cb_t, pixel_per_dva=pixel_per_dva, dataset=None)

    return log_density.squeeze().cpu().numpy()


# ── 命令列介面 ──────────────────────────────────────────────────────────────

def parse_args():
    parser = argparse.ArgumentParser(
        description='使用 DeepGaze 系列模型對自訂圖片進行視覺顯著性預測',
        formatter_class=argparse.RawTextHelpFormatter,
    )
    parser.add_argument(
        'image',
        type=str,
        help='輸入圖片路徑（支援 JPG / PNG / BMP / TIFF）',
    )
    parser.add_argument(
        '--model', '-m',
        type=str,
        default='IIE',
        choices=['I', 'IIE', 'III', 'MSDB'],
        help=(
            '選擇模型：\n'
            '  I    - DeepGaze I（基礎 AlexNet 特徵）\n'
            '  IIE  - DeepGaze IIE（多骨幹融合，空間顯著性）[預設]\n'
            '  III  - DeepGaze III（需要掃視歷史，時序顯著性）\n'
            '  MSDB - DeepGaze MSDB（CLIP+DINOv2，最新最準）\n'
        ),
    )
    parser.add_argument(
        '--centerbias', '-c',
        type=str,
        default=None,
        help='centerbias_mit1003.npy 的路徑，未提供則使用均勻分佈',
    )
    parser.add_argument(
        '--output', '-o',
        type=str,
        default=None,
        help='輸出圖片路徑（預設：與輸入同名，加上 _saliency 後綴）',
    )
    parser.add_argument(
        '--device', '-d',
        type=str,
        default=None,
        help='運算裝置（cuda / cpu，預設：自動偵測）',
    )
    parser.add_argument(
        '--pixel-per-dva',
        type=float,
        default=35.0,
        help='每視角度的像素數（MSDB 模型專用，預設 35.0）',
    )
    parser.add_argument(
        '--fixation-x',
        type=str,
        default=None,
        help='DeepGaze III 的 X 方向掃視歷史（逗號分隔，例如：512,300,500）',
    )
    parser.add_argument(
        '--fixation-y',
        type=str,
        default=None,
        help='DeepGaze III 的 Y 方向掃視歷史（逗號分隔，例如：384,300,100）',
    )
    parser.add_argument(
        '--resize',
        type=int,
        default=None,
        help='將圖片長邊縮放至此像素（建議 DeepGazeIIE/III 使用 1024）',
    )
    return parser.parse_args()


def maybe_resize(image: np.ndarray, max_side: int | None) -> np.ndarray:
    """依指定長邊限制縮放圖片"""
    if max_side is None:
        return image
    h, w = image.shape[:2]
    longer = max(h, w)
    if longer <= max_side:
        return image
    scale = max_side / longer
    new_h, new_w = int(h * scale), int(w * scale)
    img_pil = Image.fromarray(image).resize((new_w, new_h), Image.LANCZOS)
    return np.array(img_pil)


def main():
    args = parse_args()

    # ── 裝置偵測 ──
    if args.device:
        device = args.device
    else:
        device = 'cuda' if torch.cuda.is_available() else 'cpu'
    print(f'[裝置] 使用：{device}')

    # ── 載入圖片 ──
    if not os.path.isfile(args.image):
        print(f'[錯誤] 找不到圖片：{args.image}')
        sys.exit(1)
    image = load_image(args.image)
    print(f'[圖片] 原始大小：{image.shape[1]}×{image.shape[0]} (WxH)')

    image = maybe_resize(image, args.resize)
    if args.resize:
        print(f'[圖片] 縮放後大小：{image.shape[1]}×{image.shape[0]} (WxH)')

    # ── Centerbias ──
    centerbias = prepare_centerbias(image, args.centerbias)
    source = args.centerbias if (args.centerbias and os.path.isfile(args.centerbias)) else '均勻分佈（預設）'
    print(f'[Centerbias] 來源：{source}')

    # ── 掃視歷史（DeepGaze III 專用）──
    if args.model == 'III':
        if args.fixation_x and args.fixation_y:
            fx = np.array([float(v) for v in args.fixation_x.split(',')])
            fy = np.array([float(v) for v in args.fixation_y.split(',')])
        else:
            h, w = image.shape[:2]
            fx = np.array([w // 2, w // 3, 2 * w // 3, w // 4, 3 * w // 4, w // 2], dtype=float)
            fy = np.array([h // 2, h // 3, h // 4, 2 * h // 3, h // 3, 3 * h // 4], dtype=float)
            print('[提示] 未指定掃視歷史，使用預設示範路徑。可用 --fixation-x / --fixation-y 自訂。')
    else:
        fx, fy = None, None

    # ── 執行推論 ──
    print(f'[推論] 模型：DeepGaze{args.model}')
    if args.model == 'I':
        import deepgaze_pytorch
        model = deepgaze_pytorch.DeepGazeI(pretrained=True).to(device)
        model.eval()
        img_t = image_to_tensor(image, device)
        cb_t = centerbias_to_tensor(centerbias, device)
        with torch.no_grad():
            log_density = model(img_t, cb_t).squeeze().cpu().numpy()
    elif args.model == 'IIE':
        log_density = run_deepgaze2e(image, centerbias, device)
    elif args.model == 'III':
        log_density = run_deepgaze3(image, centerbias, device, fx, fy)
    elif args.model == 'MSDB':
        log_density = run_deepgaze_msdb(image, centerbias, device, args.pixel_per_dva)
    else:
        print(f'[錯誤] 未知模型：{args.model}')
        sys.exit(1)

    # ── 儲存結果 ──
    if args.output:
        output_path = args.output
    else:
        base, ext = os.path.splitext(args.image)
        output_path = f'{base}_saliency.png'

    save_result(image, log_density, output_path, fx, fy)


if __name__ == '__main__':
    main()

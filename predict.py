"""
DeepGaze custom image prediction tool.
Supports DeepGazeIIE, DeepGazeIII, and DeepGazeMSDB models.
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


# ── Utility functions ────────────────────────────────────────────────────────────────

def load_image(image_path: str) -> np.ndarray:
    """Load image and convert to RGB numpy array (H, W, 3), uint8"""
    img = Image.open(image_path).convert('RGB')
    return np.array(img)


def prepare_centerbias(image: np.ndarray, centerbias_path: str | None) -> np.ndarray:
    """
    Prepare centerbias log-density map.
    Uses .npy file if provided; otherwise uniform distribution (equal probability everywhere).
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
    """Convert (H, W, 3) uint8 numpy array to (1, 3, H, W) float tensor"""
    arr = image.transpose(2, 0, 1).astype(np.float32)
    return torch.from_numpy(arr[np.newaxis]).to(device)


def centerbias_to_tensor(centerbias: np.ndarray, device: str) -> torch.Tensor:
    """Convert (H, W) centerbias to (1, H, W) tensor"""
    return torch.from_numpy(centerbias[np.newaxis].astype(np.float32)).to(device)


def save_result(
    image: np.ndarray,
    log_density: np.ndarray,
    output_path: str,
    fixation_history_x: np.ndarray | None = None,
    fixation_history_y: np.ndarray | None = None,
):
    """Save side-by-side original image and saliency overlay."""
    saliency_map = np.exp(log_density)
    saliency_map /= saliency_map.max() + 1e-8  # normalize to [0, 1]

    has_fixations = (
        fixation_history_x is not None
        and fixation_history_y is not None
        and len(fixation_history_x) > 0
    )

    ncols = 3 if has_fixations else 2
    fig, axs = plt.subplots(1, ncols, figsize=(6 * ncols, 5))

    axs[0].imshow(image)
    axs[0].set_title('Original Image')
    axs[0].axis('off')

    axs[1].imshow(image)
    axs[1].imshow(saliency_map, cmap='jet', alpha=0.5)
    axs[1].set_title('Saliency Overlay')
    axs[1].axis('off')

    if has_fixations:
        axs[2].imshow(image)
        axs[2].plot(fixation_history_x, fixation_history_y, 'o-', color='white', linewidth=1.5, markersize=5)
        axs[2].scatter(fixation_history_x[-1], fixation_history_y[-1], s=150, color='yellow', zorder=10)
        axs[2].set_title('Scanpath')
        axs[2].axis('off')

    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close(fig)
    print(f'[Done] Result saved to: {output_path}')


# ── Model prediction functions ───────────────────────────────────────────────────────────

def run_deepgaze2e(image: np.ndarray, centerbias: np.ndarray, device: str) -> np.ndarray:
    """Run DeepGazeIIE (spatial saliency model) inference"""
    import deepgaze_pytorch
    print('[Load] DeepGazeIIE model (first run downloads ~900 MB weights)...')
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
    """Run DeepGazeIII (scanpath model) inference"""
    import deepgaze_pytorch
    print('[Load] DeepGazeIII model (first run downloads ~300 MB weights)...')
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
    """Run DeepGazeMSDB (multi-scale dataset bias model) inference"""
    import deepgaze_pytorch
    print('[Load] DeepGazeMSDB model (first run downloads ~1.5 GB weights)...')
    model = deepgaze_pytorch.DeepGazeMSDB(pretrained=True).to(device)
    model.eval()

    img_t = image_to_tensor(image, device)
    cb_t = centerbias_to_tensor(centerbias, device)

    with torch.no_grad():
        log_density = model(img_t, cb_t, pixel_per_dva=pixel_per_dva, dataset=None)

    return log_density.squeeze().cpu().numpy()


# ── Command-line interface ──────────────────────────────────────────────────────────────

def parse_args():
    parser = argparse.ArgumentParser(
        description='Predict visual saliency on custom images using DeepGaze models',
        formatter_class=argparse.RawTextHelpFormatter,
    )
    parser.add_argument(
        'image',
        type=str,
        help='Input image path (JPG / PNG / BMP / TIFF supported)',
    )
    parser.add_argument(
        '--model', '-m',
        type=str,
        default='IIE',
        choices=['I', 'IIE', 'III', 'MSDB'],
        help=(
            'Model selection:\n'
            '  I    - DeepGaze I (basic AlexNet features)\n'
            '  IIE  - DeepGaze IIE (multi-backbone fusion, spatial saliency) [default]\n'
            '  III  - DeepGaze III (requires scan history, temporal saliency)\n'
            '  MSDB - DeepGaze MSDB (CLIP+DINOv2, latest and most accurate)\n'
        ),
    )
    parser.add_argument(
        '--centerbias', '-c',
        type=str,
        default=None,
        help='Path to centerbias_mit1003.npy; uses uniform distribution if omitted',
    )
    parser.add_argument(
        '--output', '-o',
        type=str,
        default=None,
        help='Output image path (default: input name with _saliency suffix)',
    )
    parser.add_argument(
        '--device', '-d',
        type=str,
        default=None,
        help='Compute device (cuda / cpu; default: auto-detect)',
    )
    parser.add_argument(
        '--pixel-per-dva',
        type=float,
        default=35.0,
        help='Pixels per degree of visual angle (MSDB only; default 35.0)',
    )
    parser.add_argument(
        '--fixation-x',
        type=str,
        default=None,
        help='DeepGaze III X scan history (comma-separated, e.g. 512,300,500)',
    )
    parser.add_argument(
        '--fixation-y',
        type=str,
        default=None,
        help='DeepGaze III Y scan history (comma-separated, e.g. 384,300,100)',
    )
    parser.add_argument(
        '--resize',
        type=int,
        default=None,
        help='Resize longer side to this many pixels (1024 recommended for IIE/III)',
    )
    return parser.parse_args()


def maybe_resize(image: np.ndarray, max_side: int | None) -> np.ndarray:
    """Resize image to max longer-side limit"""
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

    # ── Device detection ──
    if args.device:
        device = args.device
    else:
        device = 'cuda' if torch.cuda.is_available() else 'cpu'
    print(f'[Device] Using: {device}')

    # ── Load image ──
    if not os.path.isfile(args.image):
        print(f'[Error] Image not found: {args.image}')
        sys.exit(1)
    image = load_image(args.image)
    print(f'[Image] Original size: {image.shape[1]}×{image.shape[0]} (WxH)')

    image = maybe_resize(image, args.resize)
    if args.resize:
        print(f'[Image] Resized to: {image.shape[1]}×{image.shape[0]} (WxH)')

    # ── Centerbias ──
    centerbias = prepare_centerbias(image, args.centerbias)
    source = args.centerbias if (args.centerbias and os.path.isfile(args.centerbias)) else 'uniform (default)'
    print(f'[Centerbias] Source: {source}')

    # ── Scan history (DeepGaze III only) ──
    if args.model == 'III':
        if args.fixation_x and args.fixation_y:
            fx = np.array([float(v) for v in args.fixation_x.split(',')])
            fy = np.array([float(v) for v in args.fixation_y.split(',')])
        else:
            h, w = image.shape[:2]
            fx = np.array([w // 2, w // 3, 2 * w // 3, w // 4, 3 * w // 4, w // 2], dtype=float)
            fy = np.array([h // 2, h // 3, h // 4, 2 * h // 3, h // 3, 3 * h // 4], dtype=float)
            print('[Note] No scan history specified; using default demo path. Customize with --fixation-x / --fixation-y.')
    else:
        fx, fy = None, None

    # ── Run inference ──
    print(f'[Inference] Model: DeepGaze{args.model}')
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
        print(f'[Error] Unknown model: {args.model}')
        sys.exit(1)

    # ── Save result ──
    if args.output:
        output_path = args.output
    else:
        base, ext = os.path.splitext(args.image)
        output_path = f'{base}_saliency.png'

    save_result(image, log_density, output_path, fx, fy)


if __name__ == '__main__':
    main()

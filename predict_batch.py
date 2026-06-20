"""
DeepGaze batch image prediction tool.
Process all images in a folder at once.
"""
import argparse
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import zoom
from scipy.special import logsumexp
import torch
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

SUPPORTED_EXTS = {'.jpg', '.jpeg', '.png', '.bmp', '.tiff', '.tif', '.webp'}


def load_image(path: str) -> np.ndarray:
    return np.array(Image.open(path).convert('RGB'))


def prepare_centerbias(image: np.ndarray, centerbias_path: str | None) -> np.ndarray:
    h, w = image.shape[:2]
    if centerbias_path and os.path.isfile(centerbias_path):
        template = np.load(centerbias_path).astype(np.float64)
        centerbias = zoom(template, (h / template.shape[0], w / template.shape[1]), order=0, mode='nearest')
    else:
        centerbias = np.zeros((h, w), dtype=np.float64)
    centerbias -= logsumexp(centerbias)
    return centerbias


def image_to_tensor(image: np.ndarray, device: str) -> torch.Tensor:
    arr = image.transpose(2, 0, 1).astype(np.float32)
    return torch.from_numpy(arr[np.newaxis]).to(device)


def centerbias_to_tensor(cb: np.ndarray, device: str) -> torch.Tensor:
    return torch.from_numpy(cb[np.newaxis].astype(np.float32)).to(device)


def save_result(image: np.ndarray, log_density: np.ndarray, output_path: str):
    saliency = np.exp(log_density)
    saliency /= saliency.max() + 1e-8
    fig, axs = plt.subplots(1, 2, figsize=(12, 5))
    axs[0].imshow(image)
    axs[0].set_title('Original')
    axs[0].axis('off')
    axs[1].imshow(image)
    axs[1].imshow(saliency, cmap='jet', alpha=0.5)
    axs[1].set_title('Saliency Map')
    axs[1].axis('off')
    plt.tight_layout()
    plt.savefig(output_path, dpi=120, bbox_inches='tight')
    plt.close(fig)


def parse_args():
    parser = argparse.ArgumentParser(description='DeepGaze batch image prediction tool')
    parser.add_argument('input_dir', help='Input image folder')
    parser.add_argument('--output-dir', '-o', default=None, help='Output folder (default: input_dir/saliency_output)')
    parser.add_argument('--model', '-m', default='IIE', choices=['I', 'IIE', 'MSDB'], help='Model selection (default IIE)')
    parser.add_argument('--centerbias', '-c', default=None, help='Path to centerbias_mit1003.npy')
    parser.add_argument('--device', '-d', default=None, help='cuda or cpu')
    parser.add_argument('--resize', type=int, default=None, help='Max longer-side pixels')
    parser.add_argument('--pixel-per-dva', type=float, default=35.0, help='MSDB only: pixels per degree of visual angle')
    return parser.parse_args()


def main():
    args = parse_args()

    device = args.device or ('cuda' if torch.cuda.is_available() else 'cpu')
    print(f'[Device] {device}')

    input_dir = Path(args.input_dir)
    if not input_dir.is_dir():
        print(f'[Error] Folder not found: {input_dir}')
        sys.exit(1)

    output_dir = Path(args.output_dir) if args.output_dir else input_dir / 'saliency_output'
    output_dir.mkdir(parents=True, exist_ok=True)
    print(f'[Output] Saving to: {output_dir}')

    image_paths = [p for p in sorted(input_dir.iterdir()) if p.suffix.lower() in SUPPORTED_EXTS]
    if not image_paths:
        print('[Warning] No supported image formats found.')
        sys.exit(0)
    print(f'[Found] {len(image_paths)} images')

    # Load model once
    import deepgaze_pytorch
    print(f'[Load] DeepGaze{args.model} model...')
    if args.model == 'I':
        model = deepgaze_pytorch.DeepGazeI(pretrained=True).to(device)
    elif args.model == 'IIE':
        model = deepgaze_pytorch.DeepGazeIIE(pretrained=True).to(device)
    elif args.model == 'MSDB':
        model = deepgaze_pytorch.DeepGazeMSDB(pretrained=True).to(device)
    model.eval()

    for i, img_path in enumerate(image_paths, 1):
        print(f'[{i}/{len(image_paths)}] Processing: {img_path.name}')
        try:
            image = load_image(str(img_path))
            if args.resize:
                h, w = image.shape[:2]
                longer = max(h, w)
                if longer > args.resize:
                    scale = args.resize / longer
                    new_h, new_w = int(h * scale), int(w * scale)
                    image = np.array(Image.fromarray(image).resize((new_w, new_h), Image.LANCZOS))

            centerbias = prepare_centerbias(image, args.centerbias)
            img_t = image_to_tensor(image, device)
            cb_t = centerbias_to_tensor(centerbias, device)

            with torch.no_grad():
                if args.model == 'MSDB':
                    log_density = model(img_t, cb_t, pixel_per_dva=args.pixel_per_dva, dataset=None)
                else:
                    log_density = model(img_t, cb_t)

            log_density_np = log_density.squeeze().cpu().numpy()
            out_path = output_dir / (img_path.stem + '_saliency.png')
            save_result(image, log_density_np, str(out_path))

        except Exception as e:
            print(f'  [Skip] {img_path.name}: {e}')

    print(f'\n[Done] All results saved to {output_dir}')


if __name__ == '__main__':
    main()

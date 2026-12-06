"""Leak-free image cropping and answer-masking helper for Gaokao Anki flashcards.

Prevents answer leaks on image-based cards by:
  1. Auto-fixing camera EXIF orientation (`ImageOps.exif_transpose`).
  2. Cropping diagram/question blocks with normalized (0.0-1.0) or pixel coordinates.
  3. Masking handwritten red-ink answers (`--auto-mask-red`) and/or explicit answer boxes
     (`--mask x1,y1,x2,y2`) to produce a clean question image (`*_q.jpg`) for the card front
     plus an unmasked answer image (`*_a.jpg`) for the card back (`Extra`).

Usage:
    # Auto-orient and optionally split tall image into readable top/bottom halves for inspection
    python crop_helper.py inspect <image> --out-dir inspect_tmp [--split-rows 2]

    # Crop a region and mask answer areas (outputs <out>_q.jpg and <out>_a.jpg)
    python crop_helper.py crop <image> --bbox 0.05,0.10,0.48,0.45 --out media/card_01 \
        [--auto-mask-red] [--mask 0.60,0.75,0.98,0.98] [--max-width 1200]

    # Batch crop from JSON array of job dicts
    python crop_helper.py batch crop_jobs.json
"""

import argparse
import json
import os
import sys
from collections import deque
from typing import List, Optional, Tuple

from PIL import Image, ImageDraw, ImageOps


def load_upright_image(path: str) -> Image.Image:
    """Open an image and normalize orientation according to EXIF tags."""
    img = Image.open(path)
    img = ImageOps.exif_transpose(img)
    if img.mode != 'RGB':
        img = img.convert('RGB')
    return img


def _parse_box(box_str: str, width: int, height: int) -> Tuple[int, int, int, int]:
    parts = [float(x.strip()) for x in box_str.split(',')]
    if len(parts) != 4:
        raise ValueError(f"Box must have 4 comma-separated numbers, got: {box_str}")
    x1, y1, x2, y2 = parts
    # Treat values <= 1.0 (when all <= 1.0) as normalized fractions
    if max(x1, y1, x2, y2) <= 1.0:
        px1 = int(round(x1 * width))
        py1 = int(round(y1 * height))
        px2 = int(round(x2 * width))
        py2 = int(round(y2 * height))
    else:
        px1, py1, px2, py2 = int(round(x1)), int(round(y1)), int(round(x2)), int(round(y2))

    px1 = max(0, min(px1, width - 1))
    py1 = max(0, min(py1, height - 1))
    px2 = max(px1 + 1, min(px2, width))
    py2 = max(py1 + 1, min(py2, height))
    return px1, py1, px2, py2


def detect_red_ink_boxes(
    img: Image.Image,
    min_red_diff: int = 45,
    min_red_val: int = 120,
    cell_size: int = 16,
    pad: int = 10,
    min_pixels_per_box: int = 18,
) -> List[Tuple[int, int, int, int]]:
    """Detect clustered red-ink handwriting regions on an RGB image and return padded boxes."""
    w, h = img.size
    gw = (w + cell_size - 1) // cell_size
    gh = (h + cell_size - 1) // cell_size
    grid_counts = [[0] * gw for _ in range(gh)]

    pixels = img.load()
    for y in range(0, h, 2):
        gy = y // cell_size
        for x in range(0, w, 2):
            r, g, b = pixels[x, y]
            if r >= min_red_val and (r - max(g, b)) >= min_red_diff:
                grid_counts[gy][x // cell_size] += 1

    active = {(gx, gy) for gy in range(gh) for gx in range(gw) if grid_counts[gy][gx] >= 2}
    if not active:
        return []

    # Merge nearby active grid cells (8-connected + 1-cell gap bridge)
    visited = set()
    boxes: List[Tuple[int, int, int, int]] = []
    for start in active:
        if start in visited:
            continue
        q = deque([start])
        visited.add(start)
        comp = []
        while q:
            cx, cy = q.popleft()
            comp.append((cx, cy))
            for dx in range(-2, 3):
                for dy in range(-2, 3):
                    nb = (cx + dx, cy + dy)
                    if nb in active and nb not in visited:
                        visited.add(nb)
                        q.append(nb)

        total_hits = sum(grid_counts[cy][cx] for cx, cy in comp)
        if total_hits * 4 < min_pixels_per_box:
            continue

        min_gx = min(cx for cx, _ in comp)
        max_gx = max(cx for cx, _ in comp)
        min_gy = min(cy for _, cy in comp)
        max_gy = max(cy for _, cy in comp)

        bx1 = max(0, min_gx * cell_size - pad)
        by1 = max(0, min_gy * cell_size - pad)
        bx2 = min(w, (max_gx + 1) * cell_size + pad)
        by2 = min(h, (max_gy + 1) * cell_size + pad)
        boxes.append((bx1, by1, bx2, by2))

    return boxes


def apply_masks(
    img: Image.Image,
    boxes: List[Tuple[int, int, int, int]],
    fill_color: Tuple[int, int, int] = (232, 236, 242),
    outline_color: Tuple[int, int, int] = (176, 184, 196),
) -> Image.Image:
    """Return a copy of img with opaque neutral遮挡 blocks over answer boxes."""
    masked = img.copy()
    draw = ImageDraw.Draw(masked)
    for x1, y1, x2, y2 in boxes:
        draw.rectangle([x1, y1, x2, y2], fill=fill_color, outline=outline_color, width=2)
    return masked


def _resize_if_needed(img: Image.Image, max_width: int) -> Image.Image:
    if max_width > 0 and img.width > max_width:
        ratio = max_width / float(img.width)
        new_h = max(1, int(round(img.height * ratio)))
        return img.resize((max_width, new_h), Image.Resampling.LANCZOS)
    return img


def crop_card_image(
    image_path: str,
    out_prefix: str,
    bbox: Optional[str] = None,
    mask_boxes: Optional[List[str]] = None,
    auto_mask_red: bool = False,
    max_width: int = 1200,
    quality: int = 88,
) -> dict:
    """Crop and optionally mask an image for leak-free Anki card presentation."""
    img = load_upright_image(image_path)
    if bbox:
        crop_rect = _parse_box(bbox, img.width, img.height)
        img = img.crop(crop_rect)

    all_masks: List[Tuple[int, int, int, int]] = []
    if auto_mask_red:
        all_masks.extend(detect_red_ink_boxes(img))
    for mb in mask_boxes or []:
        all_masks.append(_parse_box(mb, img.width, img.height))

    out_dir = os.path.dirname(os.path.abspath(out_prefix))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    # Strip .jpg/.png if user passed a full filename as prefix
    stem = out_prefix[:-4] if out_prefix.lower().endswith(('.jpg', '.png')) else out_prefix

    answer_img = _resize_if_needed(img, max_width)

    if all_masks:
        q_raw = apply_masks(img, all_masks)
        q_img = _resize_if_needed(q_raw, max_width)
        q_path = f'{stem}_q.jpg'
        a_path = f'{stem}_a.jpg'
        q_img.save(q_path, 'JPEG', quality=quality, optimize=True)
        answer_img.save(a_path, 'JPEG', quality=quality, optimize=True)
        print(f'[Crop+Mask] Masked {len(all_masks)} answer region(s) -> front={q_path}, back={a_path}')
        return {'front_image': q_path, 'back_image': a_path, 'mask_count': len(all_masks)}

    out_path = out_prefix if out_prefix.lower().endswith('.jpg') else f'{stem}.jpg'
    answer_img.save(out_path, 'JPEG', quality=quality, optimize=True)
    print(f'[Crop] Saved clean image ({answer_img.width}x{answer_img.height}) -> {out_path}')
    return {'front_image': out_path, 'back_image': '', 'mask_count': 0}


def inspect_image(image_path: str, out_dir: str, split_rows: int = 2, max_width: int = 1400) -> List[str]:
    """Save an EXIF-corrected image and optional overlapping row slices for clear inspection."""
    os.makedirs(out_dir, exist_ok=True)
    img = load_upright_image(image_path)
    base = os.path.splitext(os.path.basename(image_path))[0]
    outputs = []

    upright_path = os.path.join(out_dir, f'{base}_upright.jpg')
    _resize_if_needed(img, max_width).save(upright_path, 'JPEG', quality=90)
    outputs.append(upright_path)

    if split_rows > 1:
        step = img.height / float(split_rows)
        overlap = int(step * 0.08)
        for i in range(split_rows):
            y1 = max(0, int(i * step) - (overlap if i > 0 else 0))
            y2 = min(img.height, int((i + 1) * step) + (overlap if i < split_rows - 1 else 0))
            slice_img = _resize_if_needed(img.crop((0, y1, img.width, y2)), max_width)
            sp = os.path.join(out_dir, f'{base}_part{i + 1}.jpg')
            slice_img.save(sp, 'JPEG', quality=90)
            outputs.append(sp)

    print(f'[Inspect] {image_path} ({img.width}x{img.height}) -> {len(outputs)} file(s) in {out_dir}')
    return outputs


def main() -> None:
    parser = argparse.ArgumentParser(description='Leak-free image cropping and answer masking for Anki cards')
    sub = parser.add_subparsers(dest='command', required=True)

    p_insp = sub.add_parser('inspect', help='Auto-orient and slice tall photos for clear reading')
    p_insp.add_argument('image', help='Source photo path')
    p_insp.add_argument('--out-dir', default='inspect_tmp', help='Output folder')
    p_insp.add_argument('--split-rows', type=int, default=2, help='Number of vertical slices')

    p_crop = sub.add_parser('crop', help='Crop diagram/question and optionally mask answers')
    p_crop.add_argument('image', help='Source photo path')
    p_crop.add_argument('--bbox', default='', help='Crop box x1,y1,x2,y2 (0-1 normalized or pixels)')
    p_crop.add_argument('--out', required=True, help='Output prefix/path (e.g. media/card_01)')
    p_crop.add_argument('--mask', action='append', default=[], help='Answer mask box x1,y1,x2,y2 (repeatable)')
    p_crop.add_argument('--auto-mask-red', action='store_true', help='Auto-detect and mask red-ink answers')
    p_crop.add_argument('--max-width', type=int, default=1200, help='Max output width in pixels')

    p_batch = sub.add_parser('batch', help='Run batch crop jobs from JSON file')
    p_batch.add_argument('jobs_json', help='Path to JSON list of crop jobs')

    args = parser.parse_args()
    if args.command == 'inspect':
        inspect_image(args.image, args.out_dir, split_rows=args.split_rows)
    elif args.command == 'crop':
        crop_card_image(
            image_path=args.image,
            out_prefix=args.out,
            bbox=args.bbox or None,
            mask_boxes=args.mask,
            auto_mask_red=args.auto_mask_red,
            max_width=args.max_width,
        )
    elif args.command == 'batch':
        with open(args.jobs_json, 'r', encoding='utf-8-sig') as f:
            jobs = json.load(f)
        for job in jobs:
            crop_card_image(
                image_path=job['image'],
                out_prefix=job['out'],
                bbox=job.get('bbox'),
                mask_boxes=job.get('masks', []),
                auto_mask_red=bool(job.get('auto_mask_red', False)),
                max_width=int(job.get('max_width', 1200)),
            )


if __name__ == '__main__':
    main()

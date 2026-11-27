#!/usr/bin/env python3
"""Compare two screenshots of identical viewport/scroll state.

Usage:
  python visual_diff.py reference.png replica.png --out comparison

Requires Pillow (python -m pip install Pillow). Optional NumPy is not needed.
Outputs an overlay.png, heatmap.png and report.json. The metrics describe
pixel differences, not aesthetic quality. A mismatch in image dimensions is
reported and not silently rescaled.
"""

import argparse
import json
from pathlib import Path
from PIL import Image, ImageChops, ImageEnhance


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('reference')
    ap.add_argument('replica')
    ap.add_argument('--out', default='comparison')
    ap.add_argument('--threshold', type=int, default=24,
                    help='Max per-channel absolute difference for a pixel to count as close (0-255)')
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    with Image.open(args.reference) as src, Image.open(args.replica) as dst:
        ref = src.convert('RGB')
        rep = dst.convert('RGB')
        if ref.size != rep.size:
            report = {'reference_dimensions': ref.size, 'replica_dimensions': rep.size,
                      'comparable': False, 'reason': 'Different image dimensions; recapture in identical conditions.'}
            (out / 'report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
            print(json.dumps(report, indent=2))
            return 2

        width, height = ref.size
        overlay = Image.blend(ref, rep, 0.5)
        overlay.save(out / 'overlay.png')

        diff = ImageChops.difference(ref, rep)
        bright = ImageEnhance.Contrast(diff).enhance(3)
        bright.save(out / 'heatmap.png')

        hist = diff.histogram()
        n = width * height
        # For RGB diff, each channel contains n pixels and has 256 histogram bins.
        total = sum(v * hist[ch * 256 + v] for ch in range(3) for v in range(256))
        mae = total / (3 * n) if n else 0
        # A pixel differs if at least one channel exceeds threshold.
        channel_masks = [ch.point(lambda value: 255 if value > args.threshold else 0)
                         for ch in diff.split()]
        mask = ImageChops.lighter(ImageChops.lighter(channel_masks[0], channel_masks[1]), channel_masks[2])
        mismatch = n - mask.histogram()[0]
        report = {
            'reference_dimensions': [width, height],
            'replica_dimensions': [width, height],
            'comparable': True,
            'mean_absolute_rgb_difference_0_255': round(mae, 3),
            'pixels_exceeding_channel_threshold_pct': round(100 * mismatch / n, 3) if n else 0,
            'threshold': args.threshold,
            'note': 'Scores are diagnostic only; interpret dynamic regions and font antialiasing manually.',
        }
        (out / 'report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
        print(json.dumps(report, indent=2))
        return 0


if __name__ == '__main__':
    raise SystemExit(main())

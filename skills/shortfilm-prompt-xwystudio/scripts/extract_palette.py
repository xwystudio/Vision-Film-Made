#!/usr/bin/env python3
"""Extract five dominant Hex colors from one or more scene images.

Requires Pillow. Input images are sampled to a 1024-pixel maximum edge;
their color counts are weighted by original pixel area before clustering.
Transparent pixels are composited over white. Output is one comma-separated
line of five Hex colors, ordered by estimated pixel coverage.
This helper was added during installation; the supplied Markdown is unchanged.
"""

import argparse
from collections import defaultdict
from pathlib import Path
import sys

try:
    from PIL import Image, ImageOps
except ImportError:
    sys.exit("Pillow is required. Install it with: python -m pip install pillow")


def distance(a, b):
    return sum((x - y) ** 2 for x, y in zip(a, b))


def image_colors(paths):
    weights = defaultdict(float)
    for path in paths:
        with Image.open(path) as source:
            original_pixels = source.width * source.height
            image = ImageOps.exif_transpose(source)
            image.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
            if image.mode in ("RGBA", "LA") or "transparency" in image.info:
                rgba = image.convert("RGBA")
                background = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
                image = Image.alpha_composite(background, rgba).convert("RGB")
            else:
                image = image.convert("RGB")
            scale = original_pixels / (image.width * image.height)
            indexed = image.quantize(colors=64, method=Image.Quantize.MEDIANCUT)
            palette = indexed.getpalette()
            for count, index in indexed.getcolors():
                rgb = tuple(palette[index * 3:index * 3 + 3])
                weights[rgb] += count * scale
    return sorted(weights.items(), key=lambda item: (-item[1], item[0]))


def extract_palette(paths):
    points = image_colors(paths)
    if not points:
        raise ValueError("No image pixels were found.")
    cluster_count = min(5, len(points))
    centers = [points[0][0]]
    while len(centers) < cluster_count:
        color, _ = max(
            points,
            key=lambda item: item[1] * min(distance(item[0], c) for c in centers),
        )
        centers.append(color)
    for _ in range(40):
        groups = [[] for _ in centers]
        for color, weight in points:
            closest = min(range(len(centers)), key=lambda i: distance(color, centers[i]))
            groups[closest].append((color, weight))
        updated = []
        for center, group in zip(centers, groups):
            total = sum(weight for _, weight in group)
            updated.append(
                tuple(sum(color[k] * weight for color, weight in group) / total
                      for k in range(3)) if total else center
            )
        movement = max(distance(a, b) for a, b in zip(centers, updated))
        centers = updated
        if movement < 0.01:
            break
    totals = [0.0 for _ in centers]
    for color, weight in points:
        closest = min(range(len(centers)), key=lambda i: distance(color, centers[i]))
        totals[closest] += weight
    ranked = sorted(zip(centers, totals), key=lambda item: -item[1])
    colors = []
    for center, total in ranked:
        if total <= 0:
            continue
        value = "#" + "".join(f"{max(0, min(255, round(channel))):02X}" for channel in center)
        if value not in colors:
            colors.append(value)
    # A scene with fewer than five colors repeats its final real palette entry.
    while len(colors) < 5:
        colors.append(colors[-1])
    return colors[:5]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("images", nargs="+", type=Path, help="One or more scene image paths")
    args = parser.parse_args()
    for path in args.images:
        if not path.is_file():
            parser.error(f"Image file does not exist: {path}")
    try:
        print(",".join(extract_palette(args.images)))
    except (OSError, ValueError) as error:
        parser.exit(1, f"Cannot extract palette: {error}\n")


if __name__ == "__main__":
    main()

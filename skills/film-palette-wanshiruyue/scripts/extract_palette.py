#!/usr/bin/env python3
"""Print a five-color palette for one image. Requires Pillow."""

import argparse
from collections import Counter
from pathlib import Path

from PIL import Image, ImageOps


def image_colors(path):
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source)
        image.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
        if "A" in image.getbands() or "transparency" in image.info:
            rgba = image.convert("RGBA").tobytes()
            pixels = bytearray()
            weights = []
            for offset in range(0, len(rgba), 4):
                alpha = rgba[offset + 3]
                if alpha:
                    pixels.extend(rgba[offset:offset + 3])
                    weights.append(alpha)
            if not weights:
                raise ValueError("The image contains no visible pixels.")
            image = Image.frombytes("RGB", (len(weights), 1), bytes(pixels))
        else:
            image = image.convert("RGB")
            weights = None

        indexed = image.quantize(colors=64, method=Image.Quantize.MEDIANCUT)
        palette = indexed.getpalette()
        if weights is None:
            counts = {index: count for count, index in indexed.getcolors()}
        else:
            counts = Counter()
            for index, alpha in zip(indexed.tobytes(), weights):
                counts[index] += alpha

    colors = Counter()
    for index, count in counts.items():
        color = tuple(palette[index * 3:index * 3 + 3])
        colors[color] += count
    return sorted(colors.items(), key=lambda item: (-item[1], item[0]))


def distance(a, b):
    return sum((left - right) ** 2 for left, right in zip(a, b))


def color_groups(points, centers):
    groups = [[] for _ in centers]
    for color, weight in points:
        closest = min(range(len(centers)), key=lambda index: distance(color, centers[index]))
        groups[closest].append((color, weight))
    return groups


def extract_palette(path):
    points = image_colors(path)
    centers = [points[0][0]]
    while len(centers) < min(5, len(points)):
        color, _ = max(
            points,
            key=lambda item: item[1] * min(distance(item[0], center) for center in centers),
        )
        centers.append(color)

    for _ in range(40):
        updated = []
        for center, group in zip(centers, color_groups(points, centers)):
            total = sum(weight for _, weight in group)
            if total:
                center = tuple(
                    sum(color[channel] * weight for color, weight in group) / total
                    for channel in range(3)
                )
            updated.append(center)
        movement = max(distance(a, b) for a, b in zip(centers, updated))
        centers = updated
        if movement < 0.01:
            break

    totals = [sum(weight for _, weight in group) for group in color_groups(points, centers)]
    ranked = sorted(zip(centers, totals), key=lambda item: -item[1])
    colors = []
    for center, total in ranked:
        if total:
            value = "#" + "".join(f"{round(channel):02X}" for channel in center)
            if value not in colors:
                colors.append(value)
    return colors + [colors[-1]] * (5 - len(colors))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path, help="Path to the image")
    args = parser.parse_args()
    try:
        print("调色板:" + ",".join(extract_palette(args.image)))
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        parser.exit(1, f"Cannot extract palette: {error}\n")


if __name__ == "__main__":
    main()

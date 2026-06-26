#!/usr/bin/env python3
"""Convert handwritten images to UART payloads accepted by the STM32F7 firmware.

Modes:
  single  : one image -> one 28x28 block, 784 numbers
  blocks  : line image -> N cropped 28x28 blocks, 784*N numbers
  line28  : line image -> 28xW image, board performs column segmentation
  header  : line image -> -1 W H + H*W pixels, board handles arbitrary size
"""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageFilter, ImageOps


INK_THRESHOLD = 30


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build board UART payload from a handwritten image.")
    parser.add_argument("--image", required=True, type=Path, help="Input jpg/png/bmp image.")
    parser.add_argument(
        "--mode",
        choices=["single", "blocks", "line28", "header"],
        required=True,
        help="Output protocol mode.",
    )
    parser.add_argument("--chars", type=int, default=0, help="Expected char count for blocks mode. 0 means auto.")
    parser.add_argument("--output", required=True, type=Path, help="Output txt file.")
    parser.add_argument("--preview", type=Path, help="Optional preview PGM file.")
    parser.add_argument("--height", type=int, default=40, help="Output height for header mode.")
    parser.add_argument("--gap", type=int, default=2, help="Blank columns between blocks in rebuilt previews.")
    parser.add_argument(
        "--invert",
        choices=["auto", "yes", "no"],
        default="auto",
        help="Convert white background/black ink to black background/white ink.",
    )
    parser.add_argument(
        "--threshold",
        type=int,
        default=128,
        help="Binarization threshold after grayscale conversion.",
    )
    parser.add_argument(
        "--blur",
        type=float,
        default=0.0,
        help="Optional Gaussian blur radius before thresholding. Useful for low-confidence demos.",
    )
    parser.add_argument(
        "--max-width",
        type=int,
        default=180,
        help="Maximum output width for line28/header modes.",
    )
    return parser.parse_args()


def load_binary_image(path: Path, invert: str, threshold: int, blur: float) -> Image.Image:
    if not path.exists():
        raise SystemExit(f"Image not found: {path}")

    img = Image.open(path).convert("L")
    img = ImageOps.autocontrast(img)
    if blur > 0:
        img = img.filter(ImageFilter.GaussianBlur(blur))

    if invert == "yes":
        img = ImageOps.invert(img)
    elif invert == "auto":
        pixels = list(img.getdata())
        if sum(pixels) / len(pixels) > 127:
            img = ImageOps.invert(img)

    # Keep the board-side convention: background is 0, strokes are 255.
    img = img.point(lambda p: 255 if p >= threshold else 0).convert("L")
    return img


def ink_bbox(img: Image.Image, threshold: int = INK_THRESHOLD) -> tuple[int, int, int, int] | None:
    pix = img.load()
    xs: list[int] = []
    ys: list[int] = []
    for y in range(img.height):
        for x in range(img.width):
            if pix[x, y] > threshold:
                xs.append(x)
                ys.append(y)
    if not xs:
        return None
    return min(xs), min(ys), max(xs) + 1, max(ys) + 1


def crop_ink(img: Image.Image, margin: int = 2) -> Image.Image:
    box = ink_bbox(img)
    if box is None:
        return Image.new("L", (1, 1), 0)
    x0, y0, x1, y1 = box
    x0 = max(0, x0 - margin)
    y0 = max(0, y0 - margin)
    x1 = min(img.width, x1 + margin)
    y1 = min(img.height, y1 + margin)
    return img.crop((x0, y0, x1, y1))


def fit_to_28(img: Image.Image) -> Image.Image:
    img = crop_ink(img)
    img = ImageOps.contain(img, (24, 24), Image.Resampling.BILINEAR)
    img = img.point(lambda p: 255 if p >= 80 else 0).convert("L")
    canvas = Image.new("L", (28, 28), 0)
    x = (28 - img.width) // 2
    y = (28 - img.height) // 2
    canvas.paste(img, (x, y))
    return canvas


def column_segments(img: Image.Image, min_gap: int = 1) -> list[tuple[int, int]]:
    pix = img.load()
    used = [
        any(pix[x, y] > INK_THRESHOLD for y in range(img.height))
        for x in range(img.width)
    ]

    segs: list[tuple[int, int]] = []
    start: int | None = None
    gap = 0
    for x, has_ink in enumerate(used):
        if has_ink:
            if start is None:
                start = x
            gap = 0
        elif start is not None:
            gap += 1
            if gap >= min_gap:
                segs.append((start, x - gap + 1))
                start = None
                gap = 0
    if start is not None:
        segs.append((start, img.width))

    # Drop tiny noise segments.
    return [(a, b) for a, b in segs if b - a >= 2]


def split_into_chars(img: Image.Image, expected: int = 0) -> list[Image.Image]:
    cropped = crop_ink(img, margin=1)
    segs = column_segments(cropped)
    if expected and len(segs) != expected:
        # If touching strokes caused under-segmentation, fall back to equal slices.
        w = cropped.width
        segs = [(i * w // expected, (i + 1) * w // expected) for i in range(expected)]
    return [cropped.crop((x0, 0, x1, cropped.height)) for x0, x1 in segs]


def resize_line(img: Image.Image, height: int, max_width: int) -> Image.Image:
    img = crop_ink(img, margin=4)
    width = max(1, round(img.width * height / img.height))
    if width > max_width:
        width = max_width
    line = img.resize((width, height), Image.Resampling.BILINEAR)
    return line.point(lambda p: 255 if p >= 80 else 0).convert("L")


def pixels_to_text(img: Image.Image) -> list[str]:
    return [str(int(v)) for v in img.getdata()]


def fmt_pixel(value: str) -> str:
    return f"{int(value):3d}"


def save_preview(img: Image.Image, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix.lower() != ".pgm":
        path = path.with_suffix(".pgm")
    path.write_bytes(
        f"P5\n{img.width} {img.height}\n255\n".encode("ascii") + bytes(img.getdata())
    )


def format_payload_text(mode: str, values: list[str], preview_img: Image.Image, block_count: int) -> str:
    lines: list[str] = []

    if mode == "header":
        width = preview_img.width
        height = preview_img.height
        pixels = values[3:]
        lines.append(f"-1 {width} {height}")
        for y in range(height):
            start = y * width
            lines.append(" ".join(fmt_pixel(v) for v in pixels[start : start + width]))
        return "\n".join(lines) + "\n"

    if mode == "line28":
        width = preview_img.width
        height = preview_img.height
        for y in range(height):
            start = y * width
            lines.append(" ".join(fmt_pixel(v) for v in values[start : start + width]))
        return "\n".join(lines) + "\n"

    if mode in {"single", "blocks"}:
        for block_idx in range(block_count):
            base = block_idx * 784
            for y in range(28):
                start = base + y * 28
                lines.append(" ".join(fmt_pixel(v) for v in values[start : start + 28]))
            if mode == "blocks" and block_idx != block_count - 1:
                lines.append("")
        return "\n".join(lines) + "\n"

    return " ".join(values) + "\n"


def main() -> int:
    args = parse_args()
    img = load_binary_image(args.image, args.invert, args.threshold, args.blur)

    values: list[str]
    preview_img: Image.Image
    block_count = 1
    if args.mode == "single":
        preview_img = fit_to_28(img)
        values = pixels_to_text(preview_img)
    elif args.mode == "blocks":
        chars = split_into_chars(img, args.chars)
        if not chars:
            raise SystemExit("No character segment found.")
        blocks = [fit_to_28(ch) for ch in chars]
        values = []
        for block in blocks:
            values.extend(pixels_to_text(block))
        block_count = len(blocks)
        preview_img = Image.new("L", (28 * len(blocks) + args.gap * (len(blocks) - 1), 28), 0)
        x = 0
        for block in blocks:
            preview_img.paste(block, (x, 0))
            x += 28 + args.gap
        print(f"Detected chars: {len(blocks)}")
    elif args.mode == "line28":
        preview_img = resize_line(img, 28, args.max_width)
        values = pixels_to_text(preview_img)
    else:
        preview_img = resize_line(img, args.height, args.max_width)
        values = ["-1", str(preview_img.width), str(preview_img.height)] + pixels_to_text(preview_img)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(format_payload_text(args.mode, values, preview_img, block_count), encoding="ascii")
    if args.preview:
        save_preview(preview_img, args.preview)

    print(f"Wrote: {args.output}")
    print(f"Mode: {args.mode}")
    print(f"Image shape sent to board: {preview_img.height}x{preview_img.width}")
    print(f"Numbers: {len(values)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

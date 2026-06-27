#!/usr/bin/env python3
"""Convert one test image to UART payload, send it to STM32, and print response.

The mode is explicit on purpose. Example:
  python .\02_Preprocessing_UARTPayload\run_image_test.py --image 02.png --mode blocks --chars 6
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from image_to_board_payload import column_segments, ink_bbox, load_binary_image


SCRIPT_DIR = Path(__file__).resolve().parent
FINAL_ROOT = SCRIPT_DIR.parent
DEFAULT_IMAGE_DIR = FINAL_ROOT / "04_Test_Payloads" / "my_test"
DEFAULT_OUTPUT_DIR = FINAL_ROOT / "04_Test_Payloads" / "my_test_payloads"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate payload txt from an image and send it to STM32 UART."
    )
    parser.add_argument(
        "--image",
        required=True,
        help="Image path or file name under 04_Test_Payloads/my_test, e.g. 02.png",
    )
    parser.add_argument(
        "--mode",
        required=True,
        choices=["single", "blocks", "line28", "header"],
        help="single=one 28x28 char, blocks=784*N, line28=28xW, header=-1 W H + pixels",
    )
    parser.add_argument("--chars", type=int, default=0, help="Expected character count for blocks mode.")
    parser.add_argument("--height", type=int, default=42, help="Output height for header mode.")
    parser.add_argument("--blur", type=float, default=0.0, help="Optional blur for low-confidence demos.")
    parser.add_argument("--port", default="COM9", help="Serial port, default COM9.")
    parser.add_argument("--baud", type=int, default=9600, help="UART baud rate.")
    parser.add_argument("--read-seconds", type=float, default=10.0, help="Seconds to read board response.")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR, help="Directory for generated txt.")
    parser.add_argument("--max-width", type=int, default=180, help="Max width for line28/header modes.")
    parser.add_argument("--visualize", action="store_true", help="Save a PNG with boxes, labels, and confidences.")
    parser.add_argument("--visual-compose-base", help="Base expression image used for final composed visualization.")
    parser.add_argument("--visual-compose-base-chars", type=int, default=0, help="Character count of the base expression.")
    parser.add_argument("--visual-compose-replace-start", type=int, default=0, help="First char index to replace in base image.")
    parser.add_argument("--visual-compose-replace-count", type=int, default=0, help="How many chars to replace. Default uses --chars.")
    return parser.parse_args()


def resolve_image(image_arg: str) -> Path:
    image = Path(image_arg)
    if image.exists():
        return image.resolve()
    image = DEFAULT_IMAGE_DIR / image_arg
    if image.exists():
        return image.resolve()
    raise SystemExit(
        f"Image not found: {image_arg}\n"
        f"Put it under {DEFAULT_IMAGE_DIR} or pass a full path."
    )


def safe_stem(path: Path) -> str:
    return (
        path.stem.strip()
        .replace(" ", "_")
        .replace("+", "plus")
        .replace("-", "minus")
        .replace("*", "mul")
        .replace("/", "div")
        .replace("=", "eq")
    )


def run(cmd: list[str]) -> None:
    print("\n> " + " ".join(f'"{x}"' if " " in x else x for x in cmd))
    subprocess.run(cmd, check=True)


def run_capture(cmd: list[str]) -> str:
    print("\n> " + " ".join(f'"{x}"' if " " in x else x for x in cmd))
    proc = subprocess.run(cmd, check=False, capture_output=True, text=True, errors="replace")
    if proc.stdout:
        print(proc.stdout, end="" if proc.stdout.endswith("\n") else "\n")
    if proc.stderr:
        print(proc.stderr, end="" if proc.stderr.endswith("\n") else "\n", file=sys.stderr)
    if proc.returncode != 0:
        raise SystemExit(
            f"Command failed with exit code {proc.returncode}. "
            "See the output above for the real error."
        )
    return (proc.stdout or "") + (proc.stderr or "")


def parse_predictions(response: str) -> dict[int, tuple[str, float]]:
    preds: dict[int, tuple[str, float]] = {}
    pattern = re.compile(r"char\[(\d+)\]:\s*label=([^\s]+)\s+confidence=([0-9.]+)")
    for match in pattern.finditer(response):
        preds[int(match.group(1))] = (match.group(2), float(match.group(3)))
    return preds


def parse_board_boxes(response: str) -> dict[int, tuple[int, int, int, int]]:
    boxes: dict[int, tuple[int, int, int, int]] = {}
    pattern = re.compile(r"box\[(\d+)\]:\s*x=(\d+)\.\.(\d+)\s+y=(\d+)\.\.(\d+)")
    for match in pattern.finditer(response):
        idx = int(match.group(1))
        x0 = int(match.group(2))
        x1 = int(match.group(3)) + 1
        y0 = int(match.group(4))
        y1 = int(match.group(5)) + 1
        boxes[idx] = (x0, y0, x1, y1)
    return boxes


def line_crop_box(binary: Image.Image) -> tuple[int, int, int, int] | None:
    box = ink_bbox(binary)
    if box is None:
        return None
    x0, y0, x1, y1 = box
    margin = 4
    return (
        max(0, x0 - margin),
        max(0, y0 - margin),
        min(binary.width, x1 + margin),
        min(binary.height, y1 + margin),
    )


def map_board_boxes_to_original(
    image: Path,
    board_boxes: dict[int, tuple[int, int, int, int]],
    mode: str,
    header_height: int,
    max_width: int,
) -> list[tuple[int, int, int, int]]:
    if mode not in {"line28", "header"} or not board_boxes:
        return []

    binary = load_binary_image(image, invert="auto", threshold=128, blur=0.0)
    crop = line_crop_box(binary)
    if crop is None:
        return []
    cx0, cy0, cx1, cy1 = crop
    crop_w = max(1, cx1 - cx0)
    crop_h = max(1, cy1 - cy0)

    sent_h = 28 if mode == "line28" else header_height
    sent_w = max(1, round(crop_w * sent_h / crop_h))
    if sent_w > max_width:
        sent_w = max_width

    scale_x = crop_w / sent_w
    scale_y = crop_h / sent_h
    boxes: list[tuple[int, int, int, int]] = []
    for idx in sorted(board_boxes):
        bx0, by0, bx1, by1 = board_boxes[idx]
        boxes.append((
            int(round(cx0 + bx0 * scale_x)),
            int(round(cy0 + by0 * scale_y)),
            int(round(cx0 + bx1 * scale_x)),
            int(round(cy0 + by1 * scale_y)),
        ))
    return boxes


def segment_boxes_on_original(image: Path, mode: str, expected_chars: int) -> list[tuple[int, int, int, int]]:
    binary = load_binary_image(image, invert="auto", threshold=128, blur=0.0)
    box = ink_bbox(binary)
    if box is None:
        return []

    x0, y0, x1, y1 = box
    margin = 2
    x0 = max(0, x0 - margin)
    y0 = max(0, y0 - margin)
    x1 = min(binary.width, x1 + margin)
    y1 = min(binary.height, y1 + margin)

    if mode == "single":
        return [(x0, y0, x1, y1)]

    if mode == "blocks" and expected_chars > 0:
        # Fixed 784*N mode is already N independent 28x28 blocks on the board.
        # Draw equal boxes over the input ink area to mirror that protocol.
        width = x1 - x0
        return [
            (x0 + i * width // expected_chars, y0, x0 + (i + 1) * width // expected_chars, y1)
            for i in range(expected_chars)
        ]

    cropped = binary.crop((x0, y0, x1, y1))
    segs = column_segments(cropped)
    if expected_chars and len(segs) != expected_chars:
        width = cropped.width
        segs = [(i * width // expected_chars, (i + 1) * width // expected_chars) for i in range(expected_chars)]

    boxes: list[tuple[int, int, int, int]] = []
    for sx0, sx1 in segs:
        if sx1 - sx0 >= 2:
            boxes.append((x0 + sx0, y0, x0 + sx1, y1))
    return boxes


def compose_rewrite_visual_image(
    base_image: Path,
    replacement_image: Path,
    base_chars: int,
    replace_start: int,
    replace_count: int,
    output: Path,
) -> Path:
    if base_chars <= 0:
        raise SystemExit("--visual-compose-base-chars must be greater than 0.")
    if replace_count <= 0:
        raise SystemExit("--visual-compose-replace-count or --chars must be greater than 0.")
    if replace_start < 0 or replace_start + replace_count > base_chars:
        raise SystemExit("Invalid compose replace range.")

    base = Image.open(base_image).convert("RGB")
    replacement = Image.open(replacement_image).convert("L")
    base_binary = load_binary_image(base_image, invert="auto", threshold=128, blur=0.0)
    repl_binary = load_binary_image(replacement_image, invert="auto", threshold=128, blur=0.0)

    base_box = ink_bbox(base_binary)
    repl_box = ink_bbox(repl_binary)
    if base_box is None or repl_box is None:
        raise SystemExit("Cannot compose visualization: no ink box found.")

    bx0, by0, bx1, by1 = base_box
    margin = 4
    bx0 = max(0, bx0 - margin)
    by0 = max(0, by0 - margin)
    bx1 = min(base.width, bx1 + margin)
    by1 = min(base.height, by1 + margin)
    base_w = bx1 - bx0

    tx0 = bx0 + replace_start * base_w // base_chars
    tx1 = bx0 + (replace_start + replace_count) * base_w // base_chars
    ty0, ty1 = by0, by1

    rx0, ry0, rx1, ry1 = repl_box
    rx0 = max(0, rx0 - margin)
    ry0 = max(0, ry0 - margin)
    rx1 = min(replacement.width, rx1 + margin)
    ry1 = min(replacement.height, ry1 + margin)
    repl = replacement.crop((rx0, ry0, rx1, ry1))

    target_w = max(1, tx1 - tx0)
    target_h = max(1, ty1 - ty0)
    scale = min(target_w / repl.width, target_h / repl.height)
    new_w = max(1, int(round(repl.width * scale)))
    new_h = max(1, int(round(repl.height * scale)))
    repl = repl.resize((new_w, new_h), Image.Resampling.LANCZOS).convert("RGB")

    draw = ImageDraw.Draw(base)
    draw.rectangle((tx0, ty0, tx1, ty1), fill=(255, 255, 255))
    px = tx0 + (target_w - new_w) // 2
    py = ty0 + (target_h - new_h) // 2
    base.paste(repl, (px, py))

    output.parent.mkdir(parents=True, exist_ok=True)
    base.save(output)
    print(f"Composed visual base: {output}")
    return output


def confidence_color(conf: float | None) -> tuple[int, int, int]:
    if conf is None:
        return (0, 102, 255)
    if conf >= 0.85:
        return (0, 170, 80)
    if conf >= 0.70:
        return (230, 150, 0)
    return (220, 40, 40)


def first_match(response: str, patterns: list[str]) -> str | None:
    for pattern in patterns:
        match = re.search(pattern, response, flags=re.IGNORECASE)
        if match:
            return match.group(1).strip()
    return None


def parse_summary_lines(response: str) -> list[tuple[str, tuple[int, int, int]]]:
    expr = first_match(response, [r"recognized expression:\s*([^\r\n]+)"])
    calculated = first_match(response, [
        r"calculated answer:\s*([^\r\n]+)",
        r"correct answer:\s*([^\r\n]+)",
    ])
    user_answer = first_match(response, [r"user answer:\s*([^\r\n]+)"])
    judge = first_match(response, [r"judge:\s*([^\r\n]+)", r"result:\s*([^\r\n]+)"])

    lines: list[tuple[str, tuple[int, int, int]]] = []
    if expr:
        lines.append((f"recognized expression: {expr}", (30, 30, 30)))
    if calculated:
        lines.append((f"calculated answer: {calculated}", (30, 30, 30)))
    if user_answer:
        lines.append((f"user answer: {user_answer}", (30, 30, 30)))
    if judge:
        judge_upper = judge.upper()
        if "CORRECT" in judge_upper:
            color = (0, 150, 70)
        elif "LOW" in judge_upper or "UNCLEAR" in judge_upper:
            color = (230, 150, 0)
        else:
            color = (220, 40, 40)
        lines.append((f"judge: {judge}", color))
    elif "low confidence detected" in response.lower():
        lines.append(("judge: LOW_CONFIDENCE_REWRITE_REQUIRED", (230, 150, 0)))
    return lines


def append_summary_panel(
    image: Image.Image,
    lines: list[tuple[str, tuple[int, int, int]]],
    font: ImageFont.ImageFont,
) -> Image.Image:
    if not lines:
        return image

    padding = 10
    line_gap = 6
    line_heights = []
    line_widths = []
    for text, _ in lines:
        bbox = ImageDraw.Draw(image).textbbox((0, 0), text, font=font)
        line_widths.append(bbox[2] - bbox[0])
        line_heights.append(bbox[3] - bbox[1])
    panel_h = padding * 2 + sum(line_heights) + line_gap * (len(lines) - 1)
    panel_w = max(image.width, max(line_widths, default=0) + padding * 2)
    out = Image.new("RGB", (panel_w, image.height + panel_h), (255, 255, 255))
    image_x = (panel_w - image.width) // 2
    out.paste(image, (image_x, 0))
    draw = ImageDraw.Draw(out)
    draw.rectangle((0, image.height, panel_w - 1, image.height + panel_h - 1), fill=(250, 250, 250), outline=(180, 180, 180))

    y = image.height + padding
    for idx, (text, color) in enumerate(lines):
        draw.text((padding, y), text, fill=color, font=font)
        y += line_heights[idx] + line_gap
    return out


def save_visualization(
    image: Path,
    mode: str,
    expected_chars: int,
    response: str,
    output: Path,
    header_height: int,
    max_width: int,
) -> None:
    original = Image.open(image).convert("RGB")
    draw = ImageDraw.Draw(original)
    font = ImageFont.load_default()
    boxes = map_board_boxes_to_original(
        image,
        parse_board_boxes(response),
        mode,
        header_height,
        max_width,
    )
    if not boxes:
        boxes = segment_boxes_on_original(image, mode, expected_chars)
    preds = parse_predictions(response)

    for idx, (x0, y0, x1, y1) in enumerate(boxes):
        label, conf = preds.get(idx, ("?", None))
        color = confidence_color(conf)
        for inset in range(3):
            draw.rectangle((x0 - inset, y0 - inset, x1 + inset, y1 + inset), outline=color)

        text = f"{idx}: {label}"
        if conf is not None:
            text += f" {conf:.2f}"
        bbox = draw.textbbox((0, 0), text, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        tx = max(0, min(x0, original.width - tw - 4))
        ty = max(0, y0 - th - 6)
        draw.rectangle((tx, ty, tx + tw + 4, ty + th + 4), fill=color)
        draw.text((tx + 2, ty + 2), text, fill=(255, 255, 255), font=font)

    original = append_summary_panel(original, parse_summary_lines(response), font)
    output.parent.mkdir(parents=True, exist_ok=True)
    original.save(output)
    print(f"Visualization: {output}")


def main() -> int:
    args = parse_args()
    image = resolve_image(args.image)
    args.output_dir.mkdir(parents=True, exist_ok=True)

    stem = safe_stem(image)
    suffix = args.mode
    if args.mode == "blocks" and args.chars:
        suffix += f"_{args.chars}chars"
    if args.blur > 0:
        suffix += f"_blur{args.blur:g}"

    payload = args.output_dir / f"{stem}_{suffix}.txt"
    preview = args.output_dir / f"{stem}_{suffix}_preview.pgm"
    response_txt = args.output_dir / f"{stem}_{suffix}_board_response.txt"
    visual_png = args.output_dir / f"{stem}_{suffix}_visualized.png"
    composed_image = args.output_dir / f"{stem}_{suffix}_composed_input.png"
    composed_visual_png = args.output_dir / f"{stem}_{suffix}_composed_visualized.png"

    convert_cmd = [
        sys.executable,
        str(SCRIPT_DIR / "image_to_board_payload.py"),
        "--image",
        str(image),
        "--mode",
        args.mode,
        "--output",
        str(payload),
        "--preview",
        str(preview),
        "--max-width",
        str(args.max_width),
    ]
    if args.mode == "blocks" and args.chars:
        convert_cmd += ["--chars", str(args.chars)]
    if args.mode == "header":
        convert_cmd += ["--height", str(args.height)]
    if args.blur > 0:
        convert_cmd += ["--blur", str(args.blur)]

    send_cmd = [
        sys.executable,
        str(SCRIPT_DIR / "send_payload_txt.py"),
        "--port",
        args.port,
        "--baud",
        str(args.baud),
        "--payload",
        str(payload),
        "--append-newline",
        "--read-seconds",
        str(args.read_seconds),
    ]

    print(f"Input image : {image}")
    print(f"Output txt  : {payload}")
    print(f"Preview pgm : {preview}")
    print(f"Response txt: {response_txt}")
    if args.visualize:
        print(f"Visual PNG  : {visual_png}")
        if args.visual_compose_base:
            print(f"Composed PNG: {composed_visual_png}")
    print(f"UART port   : {args.port}")

    run(convert_cmd)
    response = run_capture(send_cmd)
    response_txt.write_text(response, encoding="utf-8")
    if args.visualize:
        if args.visual_compose_base:
            base_image = resolve_image(args.visual_compose_base)
            replace_count = args.visual_compose_replace_count or args.chars
            visual_image = compose_rewrite_visual_image(
                base_image,
                image,
                args.visual_compose_base_chars,
                args.visual_compose_replace_start,
                replace_count,
                composed_image,
            )
            save_visualization(
                visual_image,
                "blocks",
                args.visual_compose_base_chars,
                response,
                composed_visual_png,
                args.height,
                args.max_width,
            )
        else:
            save_visualization(
                image,
                args.mode,
                args.chars,
                response,
                visual_png,
                args.height,
                args.max_width,
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Generate report-ready figures from training_report.json and confusion_matrix.csv."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


MODEL_LAYERS = [
    ("Input", "28 x 28 x 1", "grayscale image", 0),
    ("Conv2D + ReLU", "28 x 28 x 8", "8 filters, 3 x 3, same", 80),
    ("MaxPool2D", "14 x 14 x 8", "2 x 2", 0),
    ("Conv2D + ReLU", "14 x 14 x 16", "16 filters, 3 x 3, same", 1168),
    ("MaxPool2D", "7 x 7 x 16", "2 x 2", 0),
    ("Flatten", "784", "vectorize feature map", 0),
    ("Dense + ReLU", "64", "fully connected", 50240),
    ("Dense + Softmax", "15", "15 classes", 975),
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Create model/training visualization figures.")
    parser.add_argument("--reports-dir", type=Path, default=Path("reports"))
    parser.add_argument("--output-dir", type=Path, default=Path("reports") / "figures")
    return parser.parse_args()


def load_training_report(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def load_confusion_matrix(path: Path) -> tuple[list[str], np.ndarray]:
    df = pd.read_csv(path, index_col=0)
    labels = list(df.columns)
    return labels, df.values.astype(float)


def save_training_curves(report: dict, out: Path) -> None:
    history = report["history"]
    epochs = np.arange(1, len(history["loss"]) + 1)

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8), dpi=180)
    fig.suptitle("Training Curves", fontsize=15, fontweight="bold")

    axes[0].plot(epochs, history["loss"], marker="o", label="train loss")
    axes[0].plot(epochs, history["val_loss"], marker="s", label="val loss")
    axes[0].set_xlabel("Epoch")
    axes[0].set_ylabel("Loss")
    axes[0].set_xticks(epochs)
    axes[0].grid(True, alpha=0.25)
    axes[0].legend()

    axes[1].plot(epochs, np.array(history["accuracy"]) * 100, marker="o", label="train acc")
    axes[1].plot(epochs, np.array(history["val_accuracy"]) * 100, marker="s", label="val acc")
    axes[1].set_xlabel("Epoch")
    axes[1].set_ylabel("Accuracy (%)")
    axes[1].set_xticks(epochs)
    axes[1].set_ylim(50, 100)
    axes[1].grid(True, alpha=0.25)
    axes[1].legend()

    fig.tight_layout()
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)


def save_sample_distribution(report: dict, out: Path) -> None:
    labels = report["labels"]
    counts = [report["sample_count"][label] for label in labels]
    colors = ["#4C78A8" if label.isdigit() else "#F58518" for label in labels]

    fig, ax = plt.subplots(figsize=(10, 4.8), dpi=180)
    bars = ax.bar(labels, counts, color=colors)
    ax.set_title("Dataset Sample Distribution", fontsize=15, fontweight="bold")
    ax.set_xlabel("Class")
    ax.set_ylabel("Samples")
    ax.grid(axis="y", alpha=0.25)
    for bar, value in zip(bars, counts):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 8, str(value),
                ha="center", va="bottom", fontsize=8)

    fig.tight_layout()
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)


def draw_confusion_heatmap(labels: list[str], matrix: np.ndarray, out: Path, normalized: bool) -> None:
    data = matrix.copy()
    title = "Confusion Matrix"
    fmt = "{:.0f}"
    if normalized:
        row_sum = data.sum(axis=1, keepdims=True)
        data = np.divide(data, row_sum, out=np.zeros_like(data), where=row_sum != 0) * 100
        title = "Normalized Confusion Matrix (%)"
        fmt = "{:.1f}"

    fig, ax = plt.subplots(figsize=(9.5, 8.2), dpi=180)
    im = ax.imshow(data, cmap="Blues", aspect="auto")
    ax.set_title(title, fontsize=15, fontweight="bold")
    ax.set_xlabel("Predicted label")
    ax.set_ylabel("True label")
    ax.set_xticks(np.arange(len(labels)), labels=labels)
    ax.set_yticks(np.arange(len(labels)), labels=labels)
    plt.setp(ax.get_xticklabels(), rotation=0)

    threshold = data.max() * 0.55 if data.size else 0
    for i in range(data.shape[0]):
        for j in range(data.shape[1]):
            value = data[i, j]
            if value <= 0:
                continue
            ax.text(j, i, fmt.format(value), ha="center", va="center",
                    color="white" if value > threshold else "#1f2933", fontsize=7)

    cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    cbar.ax.set_ylabel("% of class" if normalized else "count", rotation=-90, va="bottom")
    fig.tight_layout()
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)


def save_metrics_summary(report: dict, matrix: np.ndarray, out: Path) -> None:
    total = matrix.sum()
    correct = np.trace(matrix)
    cm_acc = correct / total if total else 0
    test_acc = report["test_accuracy"]
    test_loss = report["test_loss"]
    total_samples = sum(report["sample_count"].values())
    total_params = sum(layer[3] for layer in MODEL_LAYERS)

    rows = [
        ("Classes", str(len(report["labels"]))),
        ("Training samples", f"{total_samples}"),
        ("Epochs", str(report["epochs"])),
        ("Batch size", str(report["batch_size"])),
        ("Test accuracy", f"{test_acc * 100:.2f}%"),
        ("Test loss", f"{test_loss:.4f}"),
        ("Confusion-matrix accuracy", f"{cm_acc * 100:.2f}%"),
        ("Model parameters", f"{total_params:,}"),
    ]

    fig, ax = plt.subplots(figsize=(8.5, 4.8), dpi=180)
    ax.axis("off")
    ax.set_title("Training Summary", fontsize=16, fontweight="bold", pad=16)
    table = ax.table(cellText=rows, colLabels=["Metric", "Value"], cellLoc="left", loc="center")
    table.auto_set_font_size(False)
    table.set_fontsize(10)
    table.scale(1, 1.5)
    for (r, c), cell in table.get_celld().items():
        if r == 0:
            cell.set_facecolor("#E8EEF7")
            cell.set_text_props(weight="bold")
        elif c == 0:
            cell.set_facecolor("#F8FAFC")
    fig.tight_layout()
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)


def save_model_architecture(out: Path) -> None:
    total_params = sum(layer[3] for layer in MODEL_LAYERS)
    fig, ax = plt.subplots(figsize=(12.5, 5.6), dpi=180)
    ax.axis("off")
    ax.set_title(f"Lightweight CNN Architecture (total params: {total_params:,})",
                 fontsize=16, fontweight="bold", pad=18)

    x_positions = np.linspace(0.025, 0.86, len(MODEL_LAYERS))
    y = 0.50
    box_w = 0.105
    box_h = 0.26
    colors = ["#DDEBFF", "#DFF5E3", "#FDECC8", "#DFF5E3", "#FDECC8", "#F4E3FF", "#E8EEF7", "#FFDDE2"]

    for idx, (x, layer) in enumerate(zip(x_positions, MODEL_LAYERS)):
        name, shape, detail, params = layer
        rect = plt.Rectangle((x, y), box_w, box_h, transform=ax.transAxes,
                             facecolor=colors[idx], edgecolor="#2F3A4A", linewidth=1.2)
        ax.add_patch(rect)
        label = f"{name}\n{shape}\n{detail}"
        if params:
            label += f"\nparams: {params:,}"
        ax.text(x + box_w / 2, y + box_h / 2, label, transform=ax.transAxes,
                ha="center", va="center", fontsize=8)
        if idx < len(MODEL_LAYERS) - 1:
            ax.annotate("", xy=(x_positions[idx + 1] - 0.002, y + box_h / 2),
                        xytext=(x + box_w + 0.002, y + box_h / 2),
                        xycoords=ax.transAxes, textcoords=ax.transAxes,
                        arrowprops=dict(arrowstyle="->", lw=1.2, color="#2F3A4A"))

    ax.text(0.5, 0.22,
            "Input: 28 x 28 grayscale symbol | Output: 15-class softmax (0-9, +, -, *, /, =)",
            transform=ax.transAxes, ha="center", fontsize=10, color="#334155")
    fig.tight_layout()
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)


def write_index(out_dir: Path) -> None:
    index = """# Figures

This folder contains report-ready visualizations generated from `reports/training_report.json` and `reports/confusion_matrix.csv`.

| File | Content |
| --- | --- |
| `01_training_curves.png` | Training/validation loss and accuracy over 12 epochs |
| `02_sample_distribution.png` | Number of samples for each of the 15 classes |
| `03_confusion_matrix_raw.png` | Raw confusion matrix counts |
| `04_confusion_matrix_normalized.png` | Row-normalized confusion matrix in percent |
| `05_model_architecture.png` | Lightweight CNN architecture for STM32Cube.AI deployment |
| `06_metrics_summary.png` | Key metrics summary table |

"""
    (out_dir / "README.md").write_text(index, encoding="utf-8")


def main() -> int:
    args = parse_args()
    reports_dir = args.reports_dir
    out_dir = args.output_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    report = load_training_report(reports_dir / "training_report.json")
    labels, matrix = load_confusion_matrix(reports_dir / "confusion_matrix.csv")

    save_training_curves(report, out_dir / "01_training_curves.png")
    save_sample_distribution(report, out_dir / "02_sample_distribution.png")
    draw_confusion_heatmap(labels, matrix, out_dir / "03_confusion_matrix_raw.png", normalized=False)
    draw_confusion_heatmap(labels, matrix, out_dir / "04_confusion_matrix_normalized.png", normalized=True)
    save_model_architecture(out_dir / "05_model_architecture.png")
    save_metrics_summary(report, matrix, out_dir / "06_metrics_summary.png")
    write_index(out_dir)

    print(f"Figures written to: {out_dir.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

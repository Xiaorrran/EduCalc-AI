# 神经网络训练与模型导出

本目录保存 15 类手写字符识别模型的训练代码、标签表、导出模型、训练报告和可视化图。原始数据集未放入最终交付目录，避免体积过大；如需重新训练，可按 `data/raw` 的类别文件夹结构补回数据。

## 类别定义

```text
0 1 2 3 4 5 6 7 8 9 + - * / =
```

对应输出维度为 15。标签文件：

```text
labels_15class.txt
labels_15class.json
exports/labels_15class.txt
```

## 主要脚本

```text
train_15class_keras.py             训练轻量 CNN，并导出 h5/keras/tflite/int8 tflite
prepare_math_symbols_dataset.py    整理公开手写数学符号数据集
collect_symbol_samples.py          收集或抽取本地符号样本
inspect_raw_dataset.py             检查原始数据集类别和样本数量
check_training_outputs.py          检查训练完成后的模型、报告、标签文件
make_uart_payload_from_dataset.py  从数据集中抽取样本并生成串口输入
visualize_training_reports.py      根据训练报告生成 loss、acc、混淆矩阵和模型结构图
```

## 模型结构

```text
Input: 28x28x1
Conv2D: 8 filters, 3x3, ReLU, same padding
MaxPool2D: 2x2
Conv2D: 16 filters, 3x3, ReLU, same padding
MaxPool2D: 2x2
Flatten
Dense: 64, ReLU
Dense: 15, Softmax
```

该结构适合 STM32F7：模型小、输入尺寸固定、推理链路简单，便于 STM32Cube.AI 转换和部署。

## 训练命令

```bash
python train_15class_keras.py --epochs 12 --batch-size 128
```

训练输出：

```text
exports/hand_expr_15class.h5
exports/hand_expr_15class.keras
exports/hand_expr_15class.tflite
exports/hand_expr_15class_int8.tflite
reports/training_report.json
reports/confusion_matrix.csv
reports/preprocess_preview.png
```

## 可视化图

生成命令：

```bash
python visualize_training_reports.py
```

输出目录：

```text
reports/figures
```

生成的图包括：

```text
01_training_curves.png              训练/验证 loss 与 accuracy 曲线
02_sample_distribution.png          15 类样本数量分布
03_confusion_matrix_raw.png         原始计数混淆矩阵
04_confusion_matrix_normalized.png  按真实类别归一化的混淆矩阵
05_model_architecture.png           轻量 CNN 模型结构图
06_metrics_summary.png              训练摘要表
```

这些图片可直接用于实验报告、答辩 PPT 和 GitHub README。

## 部署到 STM32Cube.AI

在 STM32CubeMX 中启用 `X-CUBE-AI`，选择：

```text
exports/hand_expr_15class.tflite
```

然后执行 `Analyze` 和 `Generate Code`。生成后的 `network.c`、`network_data.c`、`network_data_params.c` 会进入固件工程的 `X-CUBE-AI/App`。

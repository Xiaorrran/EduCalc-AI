# EduCalc-AI：基于 STM32F7 与 STM32Cube.AI 的手写算式识别与智能判题系统

> 面向嵌入式 AI 课程设计的端侧手写算式识别系统。PC 端负责图片输入、串口 payload 生成和结果可视化；STM32F7 板端负责字符分割、CNN 推理、置信度判断、表达式解析和自动判题。

[![Platform](https://img.shields.io/badge/Platform-STM32F7-blue)](https://www.st.com/en/microcontrollers-microprocessors/stm32f7-series.html)
[![AI](https://img.shields.io/badge/AI-STM32Cube.AI-brightgreen)](https://www.st.com/en/embedded-software/x-cube-ai.html)
[![Model](https://img.shields.io/badge/Model-15--Class%20CNN-orange)](#神经网络模型)
[![Interface](https://img.shields.io/badge/Interface-UART-lightgrey)](#串口输入协议)
[![Status](https://img.shields.io/badge/Status-Demo%20Ready-success)](#演示任务)

---

## 项目概览

EduCalc-AI 将普通的单字符手写数字识别扩展为完整的手写算式识别与智能判题系统。用户输入一张手写算式图片，例如：

```text
5*11=55
```

系统完成：

```text
手写图片
  -> PC 端转换为串口像素 payload
  -> STM32F7 接收 ASCII 数字流
  -> 板端判断输入格式
  -> 板端字符分割与 28x28 归一化
  -> STM32Cube.AI CNN 推理
  -> 输出每个字符 label 和 confidence
  -> 重组表达式
  -> 板端计算正确答案
  -> 判断用户答案是否正确
  -> 低置信度或答案错误时进入交互重写
  -> PC 端生成可视化图片
```

支持 15 类手写字符：

```text
0 1 2 3 4 5 6 7 8 9 + - * / =
```

由于本项目使用的 STM32F7 开发板没有触摸屏和 SD 卡，最终设计采用 **PC + STM32F7 协同演示**：

| 部分 | 职责 |
|---|---|
| PC 端 | 读取手写图片，生成 UART payload，发送串口，保存串口返回日志，并绘制可视化结果 |
| STM32F7 端 | 接收像素数据，完成字符分割、归一化、CNN 推理、置信度判断、表达式解析、计算和判题 |

PC 端不负责最终识别和判题，核心 AI 推理与判题逻辑均运行在 STM32F7 板端。

---

## 演示效果

PC 端会把 STM32F7 返回的真实分割框、识别标签、置信度和判题结果画回原图。

| 固定 28 高度整行输入 | 任意高宽输入 |
|---|---|
| ![line28 visualized](04_Test_Payloads/my_test_payloads/03_line28_visualized.png) | ![header visualized](04_Test_Payloads/my_test_payloads/04_header_visualized.png) |

| 低置信度场景 | 答案重写场景 |
|---|---|
| ![low confidence visualized](04_Test_Payloads/my_test_payloads/05_blocks_6chars_blur1.2_visualized.png) | ![answer rewrite visualized](04_Test_Payloads/my_test_payloads/06_new_blocks_2chars_visualized.png) |

典型串口输出：

```text
input mode: header image 141x24, segmenting on board.
box[0]: x=1..3 y=7..24 size=3x18
box[1]: x=18..26 y=7..18 size=9x12
box[2]: x=43..52 y=9..17 size=10x9
box[3]: x=65..76 y=3..24 size=12x22
box[4]: x=91..101 y=12..17 size=11x6
box[5]: x=107..118 y=1..24 size=12x24
box[6]: x=132..140 y=3..19 size=9x17
segmented chars: 7
char[0]: label=5 confidence=0.976
char[1]: label=* confidence=1.000
char[2]: label=1 confidence=0.997
char[3]: label=1 confidence=1.000
char[4]: label== confidence=0.994
char[5]: label=5 confidence=0.980
char[6]: label=5 confidence=0.991
recognized expression: 5*11=55
calculated answer: 55
user answer: 55
judge: CORRECT
```

---

## 功能特性

| 功能 | 说明 | 状态 |
|---|---|:---:|
| 单字符识别 | 输入 784 个像素，识别一个数字或符号 | 已实现 |
| 15 类字符识别 | 支持 `0-9 + - * / =` | 已实现 |
| 固定块多字符输入 | 支持 `784*N`，每 784 个数字表示一个 28x28 字符 | 已实现 |
| 28 高度整行输入 | 支持 `28*W` 整行图像，由 STM32F7 自动切分字符 | 已实现 |
| 任意高宽图像输入 | 支持 `-1 width height pixels...` 带尺寸头输入 | 已实现 |
| 板端字符分割 | STM32F7 上按列投影检测字符外接框 | 已实现 |
| 字符裁剪与补齐 | 裁剪、缩放、居中补齐为 28x28 | 已实现 |
| Cube.AI 推理 | STM32F7 端运行轻量 CNN | 已实现 |
| 逐字符置信度 | softmax 最大概率作为 confidence | 已实现 |
| 低置信度重写 | 低于阈值时提示重写不清晰字符 | 已实现 |
| 多字符重写选择 | 多个低置信度字符时可按下标选择重写 | 已实现 |
| 表达式解析 | 解析 `A op B = C` 格式 | 已实现 |
| 板端四则运算 | STM32F7 上计算正确答案 | 已实现 |
| 智能判题 | 输出 `CORRECT`、`WRONG` 或格式错误类型 | 已实现 |
| 答案错误重写 | 答案错误时可只重写等号后的答案 | 已实现 |
| PC 可视化 | 叠加字符框、label、confidence、judge | 已实现 |
| 模型可视化 | loss、accuracy、混淆矩阵、模型结构图 | 已实现 |

---

## 系统架构

```mermaid
flowchart LR
    A["手写算式图片"] --> B["PC 预处理脚本"]
    B --> C["ASCII 像素 payload"]
    C --> D["USART1 串口发送"]
    D --> E["STM32F7 接收"]
    E --> F{"输入格式判断"}
    F --> G["784*N 固定字符块"]
    F --> H["28*W 整行图像"]
    F --> I["-1 W H 任意高宽图像"]
    G --> J["28x28 字符张量"]
    H --> K["板端列投影分割"]
    I --> K
    K --> L["裁剪/缩放/居中补齐"]
    L --> J
    J --> M["STM32Cube.AI CNN 推理"]
    M --> N["label + confidence"]
    N --> O{"低置信度?"}
    O -->|是| P["交互重写字符/整式"]
    O -->|否| Q["表达式解析"]
    Q --> R["板端计算正确答案"]
    R --> S["自动判题"]
    S --> T["串口返回结果"]
    T --> U["PC 可视化"]
```

---

## 目录结构

当前最终交付目录为 `EduCalc-AI_Final/`。实际顶层结构如下：

```text
EduCalc-AI_Final/
├─ 01_STM32F7/
│  └─ HandExprJudge/
│     ├─ .ai/                         STM32CubeMX / X-CUBE-AI 辅助配置与分析缓存
│     │  ├─ network_trained_lstm...   Cube.AI 生成/分析过程中的网络辅助文件
│     │  └─ ...                       工具自动生成文件，一般不手动修改
│     ├─ Core/
│     │  ├─ Inc/                      应用层头文件、HAL 配置和模块接口
│     │  │  ├─ app_config.h           系统参数集中配置：最大字符数、缓冲区、置信度阈值
│     │  │  ├─ app_controller.h       应用状态机接口：初始化、UART 回调、帧处理
│     │  │  ├─ image_segment.h        图像预处理与字符分割接口
│     │  │  ├─ ai_infer.h             STM32Cube.AI 推理封装接口和标签表声明
│     │  │  ├─ expr_judge.h           表达式解析、计算和判题接口
│     │  │  ├─ main.h                 CubeMX 生成的主工程头文件
│     │  │  ├─ usart.h                USART1 串口外设接口
│     │  │  ├─ crc.h                  CRC 外设接口，Cube.AI runtime 依赖
│     │  │  ├─ gpio.h                 GPIO 外设接口
│     │  │  ├─ stm32f7xx_it.h         中断服务接口
│     │  │  └─ stm32f7xx_hal_conf.h   STM32 HAL 配置文件
│     │  └─ Src/                      STM32 应用层源码、外设初始化和业务逻辑
│     │     ├─ main.c                 固件入口：HAL 初始化、主循环、UART 接收启动
│     │     ├─ app_controller.c       核心状态机：串口协议、识别调度、低置信度/答案重写
│     │     ├─ image_segment.c        输入模式判断、归一化、列投影分割、裁剪补齐 28x28
│     │     ├─ ai_infer.c             Cube.AI 初始化、ai_network_run、argmax 和 confidence
│     │     ├─ expr_judge.c           解析 A op B = C，板端四则运算与判题
│     │     ├─ usart.c                USART1 初始化，用于 PC 与 STM32F7 通信
│     │     ├─ crc.c                  CRC 外设初始化
│     │     ├─ gpio.c                 GPIO 初始化
│     │     ├─ stm32f7xx_it.c         中断服务与异常处理
│     │     ├─ stm32f7xx_hal_msp.c    HAL MSP 底层外设支持
│     │     └─ system_stm32f7xx.c     STM32F7 系统启动与时钟底层支持
│     ├─ Drivers/                     STM32 HAL / CMSIS 驱动
│     │  ├─ CMSIS/                    Cortex-M / CMSIS DSP / CMSIS NN 等通用组件
│     │  └─ STM32F7xx_HAL_Driver/     STM32F7 HAL 驱动源码和头文件
│     ├─ MDK-ARM/                     Keil MDK 工程、编译输出和下载配置
│     │  ├─ HandExprJudge.uvprojx     Keil 工程文件，打开工程主要使用它
│     │  ├─ HandExprJudge.uvoptx      Keil 工程用户选项
│     │  ├─ startup_stm32f767xx.s     STM32F767 启动汇编文件
│     │  ├─ RTE/                      Keil Run-Time Environment 配置
│     │  └─ HandExprJudge/            Keil 编译输出目录，包含 axf/hex/map/o 等中间产物
│     ├─ Middlewares/                 STM32Cube.AI runtime 等中间件
│     │  └─ ST/
│     │     └─ AI/
│     │        ├─ Inc/                Cube.AI runtime 头文件，例如 ai_platform.h
│     │        └─ Lib/                Cube.AI runtime 库文件
│     ├─ X-CUBE-AI/
│     │  ├─ App/                      Cube.AI 生成的网络结构、权重和报告
│     │  │  ├─ network.c              Cube.AI 生成的神经网络结构与运行接口
│     │  │  ├─ network.h              网络 public API、输入输出尺寸等声明
│     │  │  ├─ network_config.h       网络配置宏
│     │  │  ├─ network_data.c         模型权重数据入口
│     │  │  ├─ network_data.h         权重数据声明
│     │  │  ├─ network_data_params.c  模型权重、activation 和参数配置，体积较大
│     │  │  ├─ network_data_params.h  参数配置头文件
│     │  │  └─ network_generate_report.txt Cube.AI 代码生成报告
│     │  └─ LICENSE.txt               X-CUBE-AI 相关许可文件
│     ├─ .mxproject                   STM32CubeMX 工程元信息
│     └─ HandExprJudge.ioc            STM32CubeMX 工程配置文件
│
├─ 02_Preprocessing_UARTPayload/
│  ├─ reports/                        PC 端脚本生成的中间报告或 payload 记录
│  ├─ __pycache__/                    Python 缓存目录，可忽略
│  ├─ image_to_board_payload.py       图片转板端 payload 的主预处理脚本
│  ├─ image_to_uart_payload.py        单字符 28x28 payload 基础工具
│  ├─ make_expr_payload.py            多字符固定块表达式 payload 拼接工具
│  ├─ make_line_payload.py            固定 28 高度整行图像 payload 生成工具
│  ├─ order.txt                       演示顺序和常用命令记录
│  ├─ requirements.txt                PC 端串口与图像处理依赖
│  ├─ run_image_test.py               一条命令完成预处理、发送、接收和可视化
│  └─ send_payload_txt.py             发送 txt payload 或交互命令到串口
│
├─ 03_Neural_Network/
│  ├─ exports/                        已导出的 Keras / TFLite / INT8 模型
│  ├─ reports/                        训练报告、混淆矩阵和可视化图
│  ├─ check_training_outputs.py       检查训练产物是否完整
│  ├─ collect_symbol_samples.py       辅助整理自采集运算符样本
│  ├─ inspect_raw_dataset.py          检查原始数据集目录与类别分布
│  ├─ labels_15class.json             15 类标签 JSON 格式
│  ├─ labels_15class.txt              15 类标签文本格式
│  ├─ make_uart_payload_from_dataset.py 从数据集中抽取样本生成 UART payload
│  ├─ prepare_math_symbols_dataset.py 整理开源数学符号数据集
│  ├─ README.md                       神经网络部分说明
│  ├─ README_training_original.md     原始训练流程记录
│  ├─ requirements_15class.txt        训练环境依赖
│  ├─ train_15class_keras.py          15 类 CNN 训练与导出脚本
│  └─ visualize_training_reports.py   生成 loss、acc、混淆矩阵、模型结构等图
│
├─ 04_Test_Payloads/
│  ├─ my_test/                        视频演示使用的原始图片
│  │  ├─ test/                        单字符素材图片
│  │  ├─ +.jpg                        单字符加号测试图片
│  │  ├─ 02.png                       任务 02：固定 784*N 输入图片
│  │  ├─ 03.png                       任务 03：固定 28 高度整行输入图片
│  │  ├─ 04.png                       任务 04：任意高宽输入图片
│  │  ├─ 05.png                       任务 05：低置信度表达式图片
│  │  ├─ 05_new.jpg                   任务 05：重写字符图片
│  │  ├─ 06.png                       任务 06：低置信度 + 错误答案图片
│  │  ├─ 06_eq.jpg                    任务 06：重写等号图片
│  │  └─ 06_new.png                   任务 06：重写答案图片
│  └─ my_test_payloads/               由脚本生成的 payload、串口返回和可视化结果
│     ├─ view/                        可视化查看或临时输出目录
│     ├─ *_*.txt                      发给 STM32F7 的 ASCII payload
│     ├─ *_board_response.txt         STM32F7 串口返回日志
│     ├─ *_preview.pgm                payload 预览图
│     └─ *_visualized.png             带框选、置信度和判题结果的可视化图片
│
└─ README.md                          项目总说明，适合 GitHub 首页和交付说明
```

说明：

- `__pycache__/` 是 Python 运行缓存，不影响项目复现，可在打包时删除。
- `MDK-ARM/` 中可能包含 Keil 编译生成的中间文件和 `.axf/.hex` 输出，便于老师直接查看或重新下载。
- 原始大规模训练数据集未放入最终目录，避免交付包体积过大；训练脚本、标签、模型和报告均已保留。

---

## STM32F7 代码结构详解

Keil 工程入口：

```text
01_STM32F7/HandExprJudge/MDK-ARM/HandExprJudge.uvprojx
```

STM32 端代码已经从单个 `main.c` 拆分为多个模块。`main.c` 只负责启动和调度，真正的串口协议、图像分割、AI 推理和表达式判题分别放在独立模块中。

### Core/Src 源文件

| 文件 | 角色 | 主要职责 |
|---|---|---|
| `main.c` | 固件入口 | HAL 初始化、系统时钟配置、外设初始化、启动 UART 接收、主循环调度应用层 |
| `app_controller.c` | 应用状态机 | 解析串口帧、调度输入识别、处理低置信度重写、处理答案错误重写 |
| `image_segment.c` | 图像预处理与分割 | 判断输入模式、像素归一化、列投影分割、字符裁剪、缩放、补齐为 28x28 |
| `ai_infer.c` | Cube.AI 推理封装 | 初始化 AI 网络、设置输入输出 buffer、调用 `ai_network_run`、计算 label 和 confidence |
| `expr_judge.c` | 表达式解析与判题 | 解析 `A op B = C`，执行整数四则运算，比较用户答案并返回状态 |
| `usart.c` | 串口外设 | 初始化 USART1，用于 PC 与 STM32F7 通信 |
| `crc.c` | CRC 外设 | 初始化 CRC，Cube.AI runtime 需要该外设支持 |
| `gpio.c` | GPIO 外设 | 初始化工程中使用的 GPIO |
| `stm32f7xx_it.c` | 中断服务 | HAL 中断入口与系统异常处理 |
| `stm32f7xx_hal_msp.c` | HAL MSP | 外设底层 MSP 初始化 |
| `system_stm32f7xx.c` | 系统文件 | STM32F7 系统时钟和启动相关底层支持 |

### Core/Inc 头文件

| 文件 | 作用 |
|---|---|
| `app_config.h` | 应用参数集中配置，例如最大字符数、接收缓冲区大小、置信度阈值 |
| `app_controller.h` | 应用状态机对 `main.c` 暴露的接口 |
| `image_segment.h` | 图像预处理与字符分割模块接口 |
| `ai_infer.h` | AI 推理模块接口和标签表声明 |
| `expr_judge.h` | 表达式解析、计算和判题模块接口 |
| `main.h` | CubeMX 生成的主工程头文件 |
| `usart.h` | USART 外设接口 |
| `crc.h` | CRC 外设接口 |
| `gpio.h` | GPIO 外设接口 |
| `stm32f7xx_it.h` | 中断服务头文件 |
| `stm32f7xx_hal_conf.h` | HAL 配置文件 |

### X-CUBE-AI/App 生成文件

| 文件 | 作用 |
|---|---|
| `network.c / network.h` | Cube.AI 根据 `.tflite` 模型生成的网络结构与运行接口 |
| `network_data.c / network_data.h` | 模型权重数据入口 |
| `network_data_params.c / network_data_params.h` | 模型权重、activation 和参数配置 |
| `network_config.h` | Cube.AI 网络配置宏 |
| `network_generate_report.txt` | Cube.AI 生成模型代码时的报告 |

这些文件通常不手动修改。如果更换模型，应在 STM32CubeMX 中重新导入 `.tflite`，Analyze 后 Generate Code。

### 核心模块运行关系

```text
main.c
  -> App_Init()
  -> App_ProcessPendingFrame()
      -> ImageSegment_InputToChars()
      -> AIInfer_Run()
      -> ExprJudge_Run()
      -> 输出串口日志和交互提示
```

### app_controller.c：串口协议与交互状态机

`app_controller.c` 是 STM32 端应用层核心。它维护：

- `s_raw_input[]`：串口解析出的原始数字。
- `s_char_data[]`：分割后每个字符的 28x28 张量。
- `s_last_expr[]`：最近一次识别出的表达式。
- `s_last_confidence[]`：每个字符的置信度。
- `s_low_conf_indexes[]`：低置信度字符下标。
- `s_answer_start_index` 和 `s_answer_len`：答案位置，用于只重写答案。

主要状态包括：

```text
APP_WAIT_EXPRESSION                 等待新的完整表达式
APP_WAIT_REWRITE_COMMAND            低置信度后等待 0/1/2 命令
APP_WAIT_REWRITE_INDEX              多个低置信度字符时等待选择下标
APP_WAIT_REWRITE_CHAR               等待一个重写字符图片
APP_WAIT_REWRITE_ANSWER_COMMAND     答案错误后等待选择重写答案/整式/reset
APP_WAIT_REWRITE_ANSWER             等待新的答案图片
```

典型低置信度交互：

```text
low confidence detected.
char[0]=9 confidence=0.606: not clear, please rewrite.
command 0: rewrite unclear char
command 1: rewrite whole expression
command 2: reset for next expression
```

### image_segment.c：板端字符分割

入口函数：

```c
uint32_t ImageSegment_InputToChars(float *raw_input,
                                   uint32_t value_count,
                                   float *chars,
                                   uint32_t max_chars);
```

支持三种输入：

| 输入 | 判断条件 | 板端行为 |
|---|---|---|
| `784*N` | `value_count % 784 == 0` | 每 784 个数字直接作为一个 28x28 字符 |
| `28*W` | `value_count % 28 == 0` | 推断宽度 W，在板端按列投影分割 |
| `-1 W H pixels...` | 第一个数字为负数 | 读取宽高，还原图像后按列投影分割 |

列投影分割流程：

```text
逐列扫描
  -> 判断该列是否存在笔迹像素
  -> 连续有笔迹的列形成字符 x 区间
  -> 在 x 区间内寻找 y 方向上下边界
  -> 得到字符外接框
  -> 裁剪、缩放、居中补齐为 28x28
```

板端会输出真实分割框：

```text
box[1]: x=23..41 y=1..20 size=19x20
```

PC 可视化优先使用这些 `box[i]`，因此最终图片上的框对应 STM32F7 实际处理结果。

### ai_infer.c：Cube.AI 推理封装

类别表：

```c
const char *AIInfer_Labels[15] = {
  "0", "1", "2", "3", "4",
  "5", "6", "7", "8", "9",
  "+", "-", "*", "/", "="
};
```

推理流程：

```text
加载 28x28 输入张量
  -> ai_network_run()
  -> 读取 15 类 softmax 输出
  -> argmax 得到类别
  -> 最大概率作为 confidence
```

上层只需要调用：

```c
uint32_t AIInfer_Run(float *input, float *output, float *confidence);
```

### expr_judge.c：表达式解析与判题

支持格式：

```text
A op B = C
```

其中 `op` 支持：

```text
+ - * /
```

例如识别结果为：

```text
5*11=54
```

板端解析并计算：

```text
left operand  = 5
operator      = *
right operand = 11
user answer   = 54
calculated answer: 55
judge: WRONG
```

常见判题状态：

```text
CORRECT
WRONG
ONLY_RECOGNIZED_NO_EXPRESSION
INVALID_LEFT_NUMBER
INVALID_OPERATOR
INVALID_RIGHT_NUMBER
INVALID_EQUAL
INVALID_ANSWER
INVALID_TAIL
INVALID_OPERATOR_OR_DIVISION
```

---

## 串口输入协议

STM32F7 通过 USART1 接收 PC 端发送的 ASCII 数字。每个数字代表一个像素值，数字之间可以用空格、换行、Tab 或逗号分隔。

### 1. 固定 28x28 字符块

```text
784 * N 个数字
```

适合已经裁剪好的字符。例如 `9/3=3` 共 5 个字符，需要：

```text
784 * 5 = 3920 个数字
```

### 2. 固定 28 高度整行图像

```text
28 * W 个数字
```

板端自动推断：

```text
W = value_count / 28
```

然后在 STM32F7 上执行字符分割。

### 3. 任意高宽图像

```text
-1 width height pixels...
```

示例：

```text
-1 141 24 0 0 0 255 ...
```

板端根据 `width` 和 `height` 还原图像，再进行列投影分割。

---

## PC 端工具说明

目录：

```text
02_Preprocessing_UARTPayload/
```

| 文件 | 功能 |
|---|---|
| `image_to_board_payload.py` | 图片转板端 payload，支持 `single`、`blocks`、`line28`、`header` |
| `send_payload_txt.py` | 将 txt payload 或短命令发送到串口 |
| `run_image_test.py` | 一条命令完成图片转 payload、串口发送、读取结果、可视化 |
| `image_to_uart_payload.py` | 基础单字符图片转 payload 工具 |
| `make_expr_payload.py` | 拼接多个单字符 payload 为表达式 |
| `make_line_payload.py` | 生成固定 28 高度整行输入 |
| `order.txt` | 演示命令和测试顺序记录 |
| `requirements.txt` | PC 端脚本依赖 |

`run_image_test.py` 的输出通常包括：

```text
*_payload.txt
*_board_response.txt
*_preview.pgm
*_visualized.png
```

其中 `*_visualized.png` 适合放入报告或视频演示。

---

## 快速开始

### 1. 编译并下载 STM32 工程

打开 Keil 工程：

```text
01_STM32F7/HandExprJudge/MDK-ARM/HandExprJudge.uvprojx
```

在 Keil 中执行：

```text
Rebuild
Download
```

当前工程典型资源占用：

```text
Program Size:
Code    = 28008
RO-data = 211152
RW-data = 2732
ZI-data = 156884
```

### 2. 安装 PC 端依赖

```powershell
pip install -r .\02_Preprocessing_UARTPayload\requirements.txt
```

如果需要重新训练模型：

```powershell
pip install -r .\03_Neural_Network\requirements_15class.txt
```

如果出现 `No module named serial.tools`，通常是装错了 `serial` 包，可执行：

```powershell
pip uninstall -y serial
pip install pyserial
```

### 3. 一条命令演示

先关闭 XCOM 等可能占用 COM 口的软件：

```powershell
python .\02_Preprocessing_UARTPayload\run_image_test.py --image "04.png" --mode header --height 26 --port COM9 --visualize
```

脚本会自动完成：

```text
读取图片
  -> 生成 payload txt
  -> 发送到 COM9
  -> 打印 STM32F7 返回结果
  -> 保存可视化图片
```

---

## 演示任务

| 编号 | 任务 | 推荐命令参数 |
|---:|---|---|
| 01 | 单字符识别：`+` | `--image "+.jpg" --mode single` |
| 02 | 固定 `784*N` 输入：`9/3=3` | `--image "02.png" --mode blocks --chars 5` |
| 03 | 固定 28 高度整行输入：`13+2=15` | `--image "03.png" --mode line28` |
| 04 | 任意高宽输入：`14*3=42` | `--image "04.png" --mode header --height 26` |
| 05 | 低置信度重写：`9*8=64` | `--image "05.png" --mode blocks --chars 6 --blur 1.2` |
| 06 | 低置信度 + 计算错误：`5*11=54` | `--image "06.png" --mode header --height 26` |

示例命令：

```powershell
python .\02_Preprocessing_UARTPayload\run_image_test.py --image "+.jpg" --mode single --port COM9 --visualize
python .\02_Preprocessing_UARTPayload\run_image_test.py --image "02.png" --mode blocks --chars 5 --port COM9 --visualize
python .\02_Preprocessing_UARTPayload\run_image_test.py --image "03.png" --mode line28 --port COM9 --visualize
python .\02_Preprocessing_UARTPayload\run_image_test.py --image "04.png" --mode header --height 26 --port COM9 --visualize
```

低置信度重写示例：

```powershell
python .\02_Preprocessing_UARTPayload\run_image_test.py --image "05.png" --mode blocks --chars 6 --blur 1.2 --port COM9 --visualize
python .\02_Preprocessing_UARTPayload\send_payload_txt.py --port COM9 --text 0 --append-newline
python .\02_Preprocessing_UARTPayload\run_image_test.py --image "05_new.jpg" --mode single --port COM9 --visualize
```

答案错误重写示例：

```powershell
python .\02_Preprocessing_UARTPayload\run_image_test.py --image "06.png" --mode header --height 26 --port COM9 --visualize
python .\02_Preprocessing_UARTPayload\send_payload_txt.py --port COM9 --text 0 --append-newline
python .\02_Preprocessing_UARTPayload\run_image_test.py --image "06_eq.jpg" --mode single --port COM9 --visualize
python .\02_Preprocessing_UARTPayload\send_payload_txt.py --port COM9 --text 0 --append-newline
python .\02_Preprocessing_UARTPayload\run_image_test.py --image "06_new.png" --mode blocks --chars 2 --port COM9 --visualize
```

---

## 神经网络模型

模型输入：

```text
28x28x1 grayscale image
```

模型输出：

```text
15-class softmax
```

类别顺序：

```text
0 1 2 3 4 5 6 7 8 9 + - * / =
```

该顺序必须与 `Core/Src/ai_infer.c` 中的 `AIInfer_Labels` 保持一致。

### 模型结构

```text
Input 28x28x1
  -> Conv2D, 8 filters, 3x3, ReLU, same padding
  -> MaxPool2D, 2x2
  -> Conv2D, 16 filters, 3x3, ReLU, same padding
  -> MaxPool2D, 2x2
  -> Flatten
  -> Dense 64, ReLU
  -> Dense 15, Softmax
```

训练摘要：

```text
Classes: 15
Training samples: 8392
Epochs: 12
Batch size: 128
Test accuracy: 94.71%
Test loss: 0.1713
Model parameters: 52,463
```

模型导出：

```text
03_Neural_Network/exports/hand_expr_15class.h5
03_Neural_Network/exports/hand_expr_15class.keras
03_Neural_Network/exports/hand_expr_15class.tflite
03_Neural_Network/exports/hand_expr_15class_int8.tflite
```

### 训练可视化

| Training Curves | Sample Distribution |
|---|---|
| ![Training Curves](03_Neural_Network/reports/figures/01_training_curves.png) | ![Sample Distribution](03_Neural_Network/reports/figures/02_sample_distribution.png) |

| Confusion Matrix | Model Architecture |
|---|---|
| ![Normalized Confusion Matrix](03_Neural_Network/reports/figures/04_confusion_matrix_normalized.png) | ![Model Architecture](03_Neural_Network/reports/figures/05_model_architecture.png) |

重新生成图表：

```powershell
cd .\03_Neural_Network
python .\visualize_training_reports.py
```

---

## STM32Cube.AI 部署流程

```text
Keras/TFLite 模型
  -> STM32CubeMX 启用 X-CUBE-AI
  -> 选择 hand_expr_15class.tflite
  -> Analyze
  -> Generate Code
  -> 生成 network.c / network_data.c
  -> Keil Rebuild
  -> Download 到 STM32F7
```

注意事项：

- Cube.AI 生成代码和 `Middlewares/ST/AI` runtime 版本需要匹配。
- Keil 工程需要包含 `X-CUBE-AI/App` 源文件和头文件路径。
- 如果找不到 `ai_platform.h` 或 `network.h`，通常是 include path 缺失。
- 如果出现 `ai_network_create_and_init` 等符号未定义，通常是 `network.c` 没有加入工程。
- CRC 外设需要开启，Cube.AI runtime 可能依赖 CRC。

---

## 项目亮点

相比普通 MNIST 手写数字识别，本项目的扩展点包括：

- 从单数字分类扩展到完整手写算式识别。
- 类别从 10 类数字扩展到 15 类数字与运算符。
- 在 STM32F7 板端实现整行图像字符分割。
- 支持 `784*N`、`28*W`、`-1 width height` 三种输入协议。
- 使用 STM32Cube.AI 在 MCU 上部署轻量 CNN。
- 每个字符输出置信度，低置信度时进入交互重写。
- 多个低置信度字符时可选择下标局部重写。
- 表达式解析和四则运算在 STM32F7 端完成。
- 答案错误时支持只重写答案部分。
- PC 可视化使用 STM32F7 返回的真实分割框，展示板端处理过程。
- 保留 FP32 与 INT8 模型，便于嵌入式 AI 优化对比。

---

## 项目名称

**EduCalc-AI**

全称：

```text
EduCalc-AI：基于 STM32F7 与 STM32Cube.AI 的手写算式识别与智能判题系统
```

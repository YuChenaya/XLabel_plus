# XLabel_plus

XLabel_plus 是面向自动泊车（APA）鱼眼图像的桌面标注与核验工具。项目基于 X-AnyLabeling 4.0.6，支持旋转框检测、分割、AI 辅助标注和批次轮播核验。当前扩展版本为 `0.1.5`。

[快速开始](#快速开始) · [使用指南](#使用指南) · [文档](#文档) · [来源与许可证](#来源与许可证)

## 功能

| 功能 | OBB（旋转框检测） | SEG（分割） |
| --- | --- | --- |
| 手工标注 | 绘制和编辑旋转框 | 绘制多边形和点，支持画笔与魔术棒 |
| 对象编辑 | 为配置中的类别编辑 `extra` 属性 | 按住 `S` 吸附到邻近的已有顶点 |
| 标注格式 | LabelImg2 XML，使用 `robndbox` | Labelme JSON，新文件默认采用 5.4.1 字段结构 |
| 自适应轮播 | 按检测框数量计算停留时间 | 按多边形轮廓复杂度和点数计算停留时间 |

两种任务均支持单图和批量 AI 推理。保存前会校验当前任务的类别与几何格式。

## 快速开始

推荐在 **Windows 10/11** 上使用 **64 位 Python 3.12**。首次安装需要联网下载依赖。

在 PowerShell 中获取源码并进入项目目录。已有源码时，从项目根目录开始安装。

```powershell
git clone https://github.com/YuChenaya/XLabel_plus.git
cd XLabel_plus
```

创建虚拟环境，安装 CPU 依赖并启动。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install ".[cpu]"
.\.venv\Scripts\python.exe run.py
```

启动界面可选择 **OBB** 或 **SEG**。也可用命令行直接指定任务与图片目录。

```powershell
.\.venv\Scripts\xlabel-plus.exe --task obb --filename "D:\Datasets\batch_obb\images"
.\.venv\Scripts\xlabel-plus.exe --task seg --filename "D:\Datasets\batch_seg\images"
```

GPU 用户可按 CUDA 运行库选择 `[gpu]`、`[gpu-cu11]` 或 `[gpu-cu13]`。模型权重通过模型管理下载或从本机加载。 [Conda GPU 安装](doc/conda_gpu.md)

## 使用指南

### 批次目录

在软件中打开 `images` 或包含它的批次目录。标注与图片通过文件名主体配对，同一批次内的图片应使用唯一的文件名主体。

```text
batch_obb/
├── images/
│   └── frame_001.jpg
└── labels/
    └── frame_001.xml

batch_seg/
└── images/
    ├── frame_001.jpg
    └── frame_001.json
```

OBB 首次保存时创建 `labels`。旋转框 XML 以像素记录中心位置和边长，以弧度记录角度。`extra` 留空时省略该字段，值 `0` 会正常保存。SEG 的 JSON 与图片同目录，新文件默认设置 `imageData: null`。

### 手工标注

| 操作 | 默认快捷键 |
| --- | --- |
| 绘制 OBB 旋转框 | `O` |
| 绘制 SEG 多边形 / 点 | `P` / `Shift+P` |
| SEG 顶点吸附 | 按住 `S` |
| 隐藏选中的 SEG 多边形 / 恢复隐藏标注 | `J` / `W` |
| 上一张 / 下一张 | `A` / `D` |
| 保存 / 撤销 | `Ctrl+S` / `Ctrl+Z` |
| AI 面板 / 批量推理 | `Ctrl+A` / `Ctrl+B` |

绘制多边形、添加点或拖动顶点时，按住 `S` 会用圆环标出光标 20 屏幕像素内最近的可见顶点。吸附使用目标顶点的精确坐标，便于相邻多边形共用边界。

### 自动轮播核验

在窗口顶部设置固定停留时间，或选择 **0.5–3 秒**的自适应计时。轮播从当前文件夹第一张开始，最后一张显示满设定时长后停止。按 `A/D` 会暂停轮播并执行手动切图，「继续轮播」从当前图重新计时。顶部显示进度、标注数量和停留时间，例如 `23 / 180 · 12 个框 · 停留 2 秒`。 [轮播分档与操作说明](doc/tasks.md#自动轮播核验)

### 自定义类别

OBB 和 SEG 分别使用各自的类别白名单。可复制默认配置，修改对应任务的 `labels`。OBB 的 `extra_labels` 指定可编辑属性的类别。加载旧标注时，白名单以外的对象会保留供核查。保存前可在画布中修正类别，或更新任务配置后重新启动。 [默认任务配置](anylabeling/configs/xlabel_plus_tasks.json)

```powershell
.\.venv\Scripts\xlabel-plus.exe --task obb --task-config ".\my_tasks.json"
```

使用 `--task native` 可进入 X-AnyLabeling 原生 JSON 工作流。 [架构与数据格式说明](doc/architecture.md)

## 文档

- [安装与迁移](doc/installation.md)
- [任务操作、类别配置与轮播](doc/tasks.md)
- [架构和标注格式兼容范围](doc/architecture.md)
- [验证记录与复现命令](doc/verification.md)

在项目根目录运行回归测试。测试使用临时文件夹和合成标注。

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_xlabel_plus.py -v
```

## 来源与许可证

- **X-AnyLabeling** 提供应用框架、画布、快捷键、模型管理和 AI 推理。本项目基于 4.0.6（本地基线提交 `926017d0`）扩展。 [X-AnyLabeling 源码](https://github.com/CVHub520/X-AnyLabeling)
- **Labelme** 提供多边形及点标注的 JSON 格式参考。SEG 顶点吸附参考 LabelmeV2 的交互。 [Labelme 源码](https://github.com/wkentaro/labelme)
- **LabelImg2** 提供 OBB 的 `robndbox` 旋转框和对象级 `extra` 的 XML 格式参考。 [LabelImg2 源码](https://github.com/chinakook/labelImg2)

本项目沿用 GPL-3.0 许可证，并保留上游署名。 [LICENSE](LICENSE) · [上游 README](docs/UPSTREAM_README_zh-CN.md)

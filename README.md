# XLabel_plus

基于 **X-AnyLabeling 4.0.6**（本地基线提交 `926017d0`）的双任务标注工具，扩展版本 **0.1.5**。共享原有画布、快捷键、主题、模型管理及 AI 推理模块。

| 任务 | 主要标注 | 图片位置 | 标注位置 |
| --- | --- | --- | --- |
| OBB | 旋转框及对象级 `extra` | `批次/images/a.jpg` | `批次/labels/a.xml` |
| SEG | 多边形、点 | `批次/images/a.jpg` | `批次/images/a.json` |

OBB 输出兼容现有 LabelImg2 的 `robndbox(cx, cy, w, h, angle)` 和 `extra`：无 XML 声明、Tab 缩进、完整图片路径，像素数值最多 4 位小数、弧度最多 6 位小数。空 extra 不显示、不写入 XML；非空值（包括 0）保留。SEG 保留旧 JSON 可选字段及内嵌图片，新标注默认使用 5.4.1 字段结构且不内嵌图片。

## Windows 安装与启动

使用 Windows 10/11 64 位、Python 3.12 64 位，首次安装需要联网下载依赖。将整个项目复制到任意可写目录，在项目目录打开 PowerShell：

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install ".[cpu]"
.\.venv\Scripts\python.exe run.py
```

也可运行安装脚本，再双击 `start_windows.bat`：

```powershell
powershell -ExecutionPolicy Bypass -File .\install_windows.ps1 -Runtime cpu
```

启动后选择 OBB 或 SEG，然后打开对应批次的 `images` 目录。也支持直接选择含有 `images` 的批次目录。保存位置自动确定；OBB 首次保存会创建同级 `labels`。不同任务使用独立窗口状态；切换任务请关闭窗口后重新启动。

安装后的命令行入口（不依赖源码当前目录）：

```powershell
.\.venv\Scripts\xlabel-plus.exe
.\.venv\Scripts\xlabel-plus.exe --task obb --filename "D:\Datasets\batch\images"
.\.venv\Scripts\xlabel-plus.exe --task seg --filename "D:\Datasets\batch\images"
```

不要复制旧机器的 `.venv` 到新机器；复制源码并重新安装。项目没有本机盘符、用户名或 Conda 环境依赖。因内部包名沿用 `anylabeling`，请使用独立虚拟环境，避免与官方 X-AnyLabeling 同环境安装。

GPU 依赖沿用基线的 `gpu`、`gpu-cu11`、`gpu-cu13` 可选组，按机器驱动/CUDA 环境选择，例如将 `".[cpu]"` 换为 `".[gpu]"`。CPU/GPU Runtime 不应混装。模型权重不包含在项目内；首次使用按原有方式下载或选择本地模型，部分模型需要额外依赖，见保留的 `docs/` 和 `examples/`。

### Conda 环境安装（GPU）

也可以使用独立 Conda 环境，不需要创建 `.venv`。下例使用项目默认的 CUDA 12.x GPU 依赖组；需先准备 NVIDIA 驱动及匹配的 CUDA/cuDNN 运行库，详见 [Conda GPU 安装说明](doc/conda_gpu.md)。

在 Anaconda PowerShell Prompt 中执行，项目路径按实际位置调整：

```powershell
conda create -n xlabel-plus-gpu python=3.12 pip -y
conda activate xlabel-plus-gpu
cd "E:\Raw_dwz\modified_xanylabeling\XLabel_plus"
python -m pip install --upgrade pip
python -m pip install ".[gpu]"
python run.py
```

以后先 `conda activate xlabel-plus-gpu`，再执行 `xlabel-plus`，或在项目目录执行 `python run.py`。**现有 `install_windows.ps1` 和 `start_windows.bat` 专用于 `.venv`，不会自动使用 Conda 环境。** 未全局安装 GPU 运行库时，请使用详细说明中的 DLL 预加载方案及对应启动命令。

## 操作与属性

在 Language（语言）菜单选择简体中文后，按提示关闭并重新启动程序。0.1.4 修复了任务窗口/画布子类导致上游翻译上下文失配的问题；已经保存为简体中文的用户更新后重启即可生效。数据中的类别名和模型名称保持原值。

保持 X-AnyLabeling 默认快捷键：OBB 旋转框 `O`，SEG 多边形 `P`、点 `Shift+P`，前后图片 `A/D`，保存 `Ctrl+S`，撤销 `Ctrl+Z`，AI 面板 `Ctrl+A`，批量 AI `Ctrl+B`。自定义快捷键仍通过原设置界面配置。

SEG 画布中的类别文字锚定到多边形的真实顶点或点标注本身，不再使用可能落在轮廓外的外接框左上角；文字与锚点之间保持固定屏幕间距，并在靠近画布边缘时自动翻转、约束到可见区域，缩放和平移不会改变其相对关系。

OBB 类别文字锚定旋转框的实际左上顶点，优先显示在框外上方，避免覆盖该框。靠近可见区域边缘时选择其他框外位置；缩放、滚动时跟随顶点，目标移出视野时文字随之移出，不固定在屏幕边缘。极端情况下框外没有足够显示空间时允许文字被裁切。

OBB 右侧对象列表仅在属性非空时显示 `slot [extra=1]` 等摘要。默认需要属性的类别为 `car / threecycle / slot / grass_slot / tech_slot / lock`，选中后保留下拉编辑框，可留空或选择 0/1；未指定 0/1 的业务含义，程序不推断，也不给其他类别自动添加 extra。点击画布或对象列表选中后，移开鼠标不会清除选择和属性面板；点击空白或另选对象才改变选择。

类别配置位于 [anylabeling/configs/xlabel_plus_tasks.json](anylabeling/configs/xlabel_plus_tasks.json)。OBB/SEG 的 `labels` 是固定类别白名单，Ctrl+E 类别窗口支持输入类别名、原有补全和列表选择，确认时必须匹配已有类别；不能新增类别或导入另一份类别列表，`--labels` 仅在 native 使用。新增类别必须编辑当前任务的 `labels` 后重启。可以复制为自己的 JSON，再通过 `--task-config "D:\config\tasks.json"` 加载；安装包用户建议使用此方式维护独立配置。没有配置 extra 属性的白名单类别仍可正常标注。

旧标注中的未知类别保留在对象列表中并提示处理，不加入候选类别，也不自动删除或改名；将对象改为已配置类别，或更新配置并重启后才可保存。AI 单图/批量结果包含未知类别时拒绝整次结果，已有标注含未知类别时也拒绝 AI 覆盖。AI 内部提示点/框不受业务类别限制，不写入主标注文件。

AI 推理服务源码保持与基线一致。单图结果、批量结果、远程视频传播通过任务读写适配层保存，模型输出类别需与当前任务白名单匹配。OBB 的普通矩形结果可精确转为零角度旋转框，SEG 的矩形/旋转框可精确转为多边形；不支持的图形会提示错误，不会用近似几何覆盖原文件。需要 extra 的 AI 新目标留待人工确认。

程序只持久化规定的 XML/JSON，不创建或读取 `.xlabel_plus/obb/*.json`、`.xlabel_plus/seg/*.json`。AI 分数、对象锁定、审核状态等标准格式无法表达的运行时状态不会跨重启保存；任务界面隐藏依赖审核状态的操作。批量 AI 的“替换”只以主标注中的对象为准，无法跨重启识别之前的锁定状态。

## 原生功能与兼容范围

OBB/SEG 模式使用精简手工工具界面及固定输出路径。基线中直接操作原生 JSON 的批量格式转换、全目录管理和训练菜单不在这两个任务界面展示，可用以下命令进入保留的原生工作流：

```powershell
.\.venv\Scripts\xlabel-plus.exe --task native
```

`native` 使用原生 X-AnyLabeling JSON，**不能直接读写本项目的 OBB XML**。需要输出当前业务数据时应使用 OBB/SEG。AI 模型选择、参数、提示点/提示框、设备管理不按任务删减；原格式无法表达的几何仍受保存校验约束。

## 文档与验证

- [安装与迁移](doc/installation.md)
- [双任务操作说明](doc/tasks.md)
- [数据兼容、AI 接入与扩展边界](doc/architecture.md)
- [验证记录与复现命令](doc/verification.md)
- [上游功能文档入口](docs/README.md)

扩展测试只使用临时目录，不会修改现有 Data：

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_xlabel_plus.py -v
.\.venv\Scripts\python.exe scripts/verify_task_data.py --data-root "D:\Datasets\Data"
.\.venv\Scripts\python.exe scripts/verify_task_data.py --data-root "D:\Datasets\Data" --through-shape
```

保留上游 GPL-3.0 许可证及署名。原始产品说明保存在 `docs/UPSTREAM_README*.md`。这是本地派生项目，官方发布渠道不会分发这里的任务扩展。

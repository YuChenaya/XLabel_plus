# Windows + Conda GPU 安装

本说明适用于 XLabel_plus 的 NVIDIA GPU / ONNX Runtime 工作流。仅补充文档，不修改程序或安装脚本。以下命令供用户在目标机器执行，本次文档更新没有创建环境、安装依赖或验证实际 GPU 推理。

## 1. 准备条件

- Windows 10/11 64 位，Anaconda 或 Miniconda，独立 Python 3.12 环境。
- 支持所选 CUDA 版本的 NVIDIA GPU 和驱动。在终端执行 `nvidia-smi`，确认驱动可正常识别显卡；能显示显卡不代表 CUDA/cuDNN 运行库已配置完成。
- Windows 的 Microsoft Visual C++ x64 运行库。安装来源及要求参见 [ONNX Runtime 安装要求](https://onnxruntime.ai/docs/install/#requirements)。

主流程使用本项目 `gpu` 依赖组，即 CUDA 12.x + cuDNN 9.x。建议准备 CUDA 12.8 及与之匹配的 cuDNN 9.x Windows 版本；系统安装步骤参考 [NVIDIA CUDA Windows 指南](https://docs.nvidia.com/cuda/cuda-installation-guide-microsoft-windows/)和 [cuDNN Windows 指南](https://docs.nvidia.com/deeplearning/cudnn/installation/latest/windows.html)。进入官方文档时注意选择 CUDA 12 系列，不要直接照搬最新 CUDA 13 的安装版本。

采用系统运行库方案时，将实际 CUDA `bin` 和包含 cuDNN DLL 的目录加入 Windows `PATH`，然后重新打开终端。不要把其他电脑的驱动目录直接复制过来。如果不希望全局安装 CUDA/cuDNN，可改用第 5 节的环境内运行库方案。

## 2. 创建环境并安装项目

打开 Anaconda PowerShell Prompt（或已经能够使用 `conda activate` 的 PowerShell）。`xlabel-plus-gpu` 是示例环境名，可以改名；项目路径也可以换到其他盘符。

```powershell
conda create -n xlabel-plus-gpu python=3.12 pip -y
conda activate xlabel-plus-gpu
cd "E:\Raw_dwz\modified_xanylabeling\XLabel_plus"
python -c "import sys; print(sys.executable)"
python -m pip install --upgrade pip
python -m pip install ".[gpu]"
python -m pip check
```

确认打印的 Python 属于刚创建的 Conda 环境。不要装到 `base`、不要使用 `pip --user`，也不要再创建 `.venv`。Conda 负责环境和 Python，项目 Python 依赖交由该环境中的 pip 安装；参考 [Conda 官方的 pip 使用建议](https://docs.conda.io/projects/conda/en/latest/user-guide/tasks/manage-environments.html#using-pip-in-an-environment)。

本项目内部包名仍为 `anylabeling`，不要在同一环境安装官方 `x-anylabeling-cvhub`。CPU 包 `onnxruntime` 与 GPU 包 `onnxruntime-gpu` 不能混装；已有混装时优先重新创建干净环境，避免卸载共享文件后损坏另一包。

若需要继续开发，可将安装命令换成 `python -m pip install -e ".[gpu]"`。普通安装后源码有更新，应重新安装以更新 `xlabel-plus` 命令使用的安装副本。

## 3. 启动 OBB / SEG

系统 CUDA/cuDNN DLL 已配置正确时：

```powershell
conda activate xlabel-plus-gpu
xlabel-plus
```

启动后选择任务，或直接指定任务和数据目录：

```powershell
xlabel-plus --task obb --filename "D:\Datasets\det_batch\images"
xlabel-plus --task seg --filename "D:\Datasets\seg_batch\images"
```

在项目根目录也可用 `python run.py`。只有采用系统 DLL 可被正常找到的方案时，才直接使用本节启动方式；第 5 节的 pip 运行库方案需要使用那一节的预加载启动命令。

现有 `install_windows.ps1` 创建 `.venv`，`start_windows.bat` 固定调用 `.venv` 中的 Python。它们不是 Conda 脚本，本次也没有修改它们。Conda 用户不要依靠双击这个 bat 来启动自己的 Conda 环境。

## 4. 检查 GPU 是否可用

先检查安装及 ONNX Runtime 声明的 Provider：

```powershell
python -m pip show onnxruntime-gpu
python -c "import onnxruntime as ort; print('ORT:', ort.__version__); print('Providers:', ort.get_available_providers())"
```

列表中应有 `CUDAExecutionProvider`，但这只说明安装包包含 CUDA Provider，并不证明 DLL、模型或实际计算已成功使用 GPU。进一步用实际可用的 ONNX 模型创建会话，模型路径自行替换：

```powershell
python -c "import onnxruntime as ort; s=ort.InferenceSession(r'D:\Models\model.onnx', providers=['CUDAExecutionProvider']); print(s.get_providers()); assert 'CUDAExecutionProvider' in s.get_providers(), 'CUDA provider initialization failed'"
```

这一步确认 CUDA 会话初始化，不代表所有算子都在 GPU 上执行。最后在软件原有设备设置中选择 GPU，重新加载适配任务的模型，实际运行一次单图/批量标注，并检查日志是否出现 DLL 错误或回退 CPU；可另开终端使用 `nvidia-smi -l 1` 辅助观察。

模型本身的自定义算子、算子版本、TensorRT/PyTorch 等附加依赖可能导致独立问题。安装 `.[gpu]` 主要解决 ONNX Runtime GPU 依赖，不等于安装了所有 AI 后端。PyTorch、TensorRT 等仍按对应模型的 `examples/` 配置。

## 5. 可选：运行库装在 Conda 环境内

如果系统没有配置 CUDA/cuDNN DLL，可在已激活的同一 Conda 环境中，用 pip 安装 ONNX Runtime 的运行库 extras；这是 Python 包方案，不是 Conda 的 `cudatoolkit` 安装命令：

```powershell
python -m pip install "onnxruntime-gpu[cuda,cudnn]>=1.21,<1.27"
python -m pip check
python -c "import onnxruntime as ort; ort.preload_dlls(directory=''); ort.print_debug_info()"
```

保留 `<1.27` 是为了匹配本项目 CUDA 12 的 `gpu` 依赖边界。DLL 预加载接口从 ORT 1.21 起提供，操作依据 [ONNX Runtime 官方 Preload DLLs 说明](https://onnxruntime.ai/docs/execution-providers/CUDA-ExecutionProvider.html#preload-dlls)。此方案仍需要可用的 NVIDIA 驱动。

当前项目未自动调用 `preload_dlls()`，因此每次启动时，在**同一个 Python 进程**里先预加载，再调用原入口；不需要改源码：

```powershell
conda activate xlabel-plus-gpu
python -c "import onnxruntime as ort; ort.preload_dlls(directory=''); from anylabeling.app import main; main()"
```

也可以在该命令后追加 `--task obb` 或 `--task seg`。不能先单独执行一次 preload 命令，再执行 `xlabel-plus` 并期待预加载跨进程生效。第 4 节的会话检查同样需要在创建 `InferenceSession` 前加入 `ort.preload_dlls(directory='')`。

## 6. 其他版本、排错与迁移

以下为当前项目 `pyproject.toml` 的依赖分组，不应在一个环境连续安装多个组。cuDNN 必须和实际 ONNX Runtime 构建匹配，参考 [CUDA Provider 官方兼容表](https://onnxruntime.ai/docs/execution-providers/CUDA-ExecutionProvider.html#requirements)。

| 环境系列 | 从项目根目录安装 | 项目限定的 ORT GPU 版本 | cuDNN 系列 |
| --- | --- | --- | --- |
| CUDA 12.x，本说明主流程 | `python -m pip install ".[gpu]"` | `>=1.18.1,<1.27` | 9.x |
| CUDA 11.x，旧环境 | `python -m pip install ".[gpu-cu11]"` | `>=1.15,<1.19` | 以实际构建为准，旧 CUDA 11 构建使用 8.x |
| CUDA 13.x | `python -m pip install ".[gpu-cu13]"` | `>=1.27,<1.28` | 9.x |

不要在本项目 `gpu` 环境里单独执行不带版本约束的 `pip install --upgrade onnxruntime-gpu`，以免越过项目上限。第 5 节命令仅针对 CUDA 12，不直接用于其他系列；本说明未为 CUDA 11/13 提供完整重装验证。

- `conda activate` 无效：使用 Anaconda PowerShell Prompt；普通 PowerShell 可按 Conda 官方说明初始化后重新打开。不要在错误的 Python 环境继续安装。
- DLL load failed / error 126：检查 VC++ 运行库、CUDA/cuDNN 主版本、DLL 路径；安装了包不代表运行库已被当前进程找到。
- `pip check` 报冲突：先解决冲突再启动，不要忽略输出或直接改成 CPU 包覆盖 GPU 包。
- 软件可打开但推理慢：核对 GPU 设置、真实会话 Provider 和模型日志；软件启动成功不等于 GPU 验证通过。
- 搬到另一台 Windows：复制整个项目和所需模型，按本文重新创建 Conda 环境；不要直接复制旧机器的 Conda 环境文件夹。依赖、显卡驱动及模型路径都需在目标机重新核对。

更多目录规则和数据迁移说明见[安装与迁移](installation.md)及[任务手册](tasks.md)。

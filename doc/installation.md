# 安装与迁移

本项目是 XLabel_plus，不是官方发布包。安装官方 `x-anylabeling-cvhub` 不会包含本项目的双任务功能。请从本项目根目录安装。

## Windows 源码安装

推荐 Windows 10/11、64 位 Python 3.12、独立虚拟环境。Python 元数据兼容下限沿用基线的 3.11；本次实际验证版本为 3.12.14。安装阶段需要联网，模型权重另行下载。

```powershell
cd "D:\Programs\XLabel_plus"
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install ".[cpu]"
.\.venv\Scripts\python.exe run.py
```

将示例路径换成实际位置。也可以使用根目录 `install_windows.ps1 -Runtime cpu`，然后双击 `start_windows.bat`。两个脚本都以自身位置为根目录，支持空格和中文路径。安装脚本遇到 pip 失败会中止并报告错误，不会宣告安装成功。

CPU 与 GPU Runtime 选择一个，不要混装。GPU 可选组完全沿用基线：`gpu`（CUDA 12）、`gpu-cu11`、`gpu-cu13`；能否运行取决于实际驱动、运行库及模型后端，不因安装 Python 包就自动具备 GPU 条件。自定义模型、分割大模型等额外依赖遵循 `docs/` 与对应 `examples/` 的说明。

安装后可从任意工作目录启动：

```powershell
& "D:\Programs\XLabel_plus\.venv\Scripts\xlabel-plus.exe" --task obb --filename "D:\Datasets\batch\images"
& "D:\Programs\XLabel_plus\.venv\Scripts\xlabel-plus.exe" --task seg --filename "D:\Datasets\batch\images"
```

修改源码后，普通安装需要重新执行 `pip install ".[cpu]"`，以更新安装副本。开发期间可改用 `pip install -e ".[cpu]"`。

## Conda GPU 安装

已有 Anaconda/Miniconda 时，可改用独立 Conda 环境；无需再建立 `.venv`。参见 [Windows + Conda GPU 完整步骤](conda_gpu.md)，包含 CUDA 12.x 安装、GPU 检查、OBB/SEG 启动、运行库缺失时的预加载方案及迁移注意事项。

本页之前的 `.venv` 命令和两个 Windows 脚本属于另一种安装方式，不能与 Conda 启动步骤混用。Conda 用户应激活环境后使用 `python run.py` 或已安装的 `xlabel-plus` 入口。

## 配置与迁移

- 默认工作目录：Windows `%LOCALAPPDATA%/XLabel_plus`；无此环境变量时使用用户目录下 `.config/XLabel_plus`。包含原生设置文件及工作数据，可用 `--work-dir` 指定可写目录。
- OBB/SEG/native 的窗口布局分别保存在 XLabel_plus 的 QSettings 命名空间，不覆盖原 X-AnyLabeling 的窗口设置。
- 业务类别配置通过 `--task-config` 选择 JSON，不需要修改程序。参见[任务说明](tasks.md)。
- 模型配置内用户填写的绝对权重路径不可能自动跨机器有效；迁移时复制权重，并重新选择本地模型或修正配置路径。
- 批次迁移只需保留 `images` 和 OBB 的 `labels`；程序不生成或依赖 `.xlabel_plus` 辅助目录。不得只迁移 XML/JSON 而丢掉对应图片。
- 不复制 `.venv`、`build`、`dist`、`.install-check`、`test_artifacts` 或本机模型缓存到另一台机器当作可执行环境。复制源码，在目标机重新安装。

项目内部包名仍为 `anylabeling`，必须避免与官方包安装到同一个环境。不要依赖当前机器的 Conda 环境名称或固定盘符。

## 离线安装准备

可在联网、同架构和同 Python 版本的 Windows 机器准备 wheel 集合：

```powershell
.\.venv\Scripts\python.exe -m pip wheel ".[cpu]" --wheel-dir wheelhouse
```

将 wheelhouse 和源码带到目标机，创建虚拟环境后安装本地 wheel：

```powershell
.\.venv\Scripts\python.exe -m pip install --no-index --find-links wheelhouse "xlabel-plus[cpu]"
```

模型权重不属于上述 wheel 依赖，需要提前准备。未提供包含驱动或所有 AI 模型的独立 EXE。

## 常见问题

启动脚本提示没有 `.venv`：先完成安装。Qt DLL/平台插件报错：检查 64 位 Python、独立环境、操作系统运行库，不要混用其他软件的 Qt 路径。`ModuleNotFoundError`：检查执行的 Python 与安装依赖的 Python 是否相同。第一次启动不能下载模型：不影响手工标注，可另行配置本地权重。

本次已验证本机 Windows 的源码启动及 wheel 安装后启动；未声称在所有 Windows/驱动组合完成实机测试。

# 验证记录

## 固定类别白名单（2026-10-12）

Windows / Python 3.11.14 / Qt 6.11.0，使用临时图片、配置与 Qt offscreen 验证，未改写业务标注数据。

- 扩展测试 `tests.test_xlabel_plus`：31 / 31 通过。覆盖配置校验、类别弹窗文字输入与白名单确认校验、前缀/包含补全、手工改类与数字快捷键拦截、设置重建、native 兼容、独立配置重启加载、真实 CLI 拒绝 `--labels`、未知历史类别保留与失败保存保护，以及单图/批量 AI 的追加和替换拦截、内部提示形状兼容。
- 原标注逻辑 `tests/test_labeling`：97 / 97 通过。
- 原设置测试 `tests/test_settings`：38 / 38 通过。该测试集先创建 `QCoreApplication`、后运行窗口测试，直接 discovery 会提前退出；本次从测试入口预先创建并持有 `QApplication`，再加载完整测试集，未改动原设置测试。Windows 另设置 `QT_QPA_FONTDIR` 为系统 Fonts 目录，避免字体用例因无可用字体跳过。
- `scripts/smoke_startup.py --task obb/seg --language zh_CN`：两个任务的真实 CLI 启动、加载、保存均通过。

本次共 166 项单元/界面回归通过。类别限制集中于 `xlabel_plus` 扩展层，原标注窗口与设置重建仅增加弹窗类接入点，CLI 增加任务参数检查。XML/JSON 编解码、原子保存、旋转交互、模型推理实现未改动；此次不包含旧电脑 WinError 5 保存问题的修复，也未在该电脑实测。

设置测试的复现入口（在已有运行依赖的环境执行）：

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
$env:QT_QPA_FONTDIR = Join-Path $env:WINDIR 'Fonts'
@'
import sys, unittest
from PyQt6 import QtWidgets
app = QtWidgets.QApplication([])
suite = unittest.defaultTestLoader.discover('tests/test_settings')
result = unittest.TextTestRunner().run(suite)
sys.exit(not result.wasSuccessful())
'@ | python -B -
```

## 0.1.5 OBB 类别文字布局（2026-09-28）

新增旋转框文字布局回归，覆盖多种旋转角、0.5/1/2 倍缩放、视图平移、等价顶点顺序、滚动视口边缘和锚点离屏。验证文字位于自身旋转框之外、随平移保持一致位移、几何点未被修改。双任务扩展测试 23 项、原画布测试 82 项通过。

## 0.1.4 语言修复（2026-09-28）

复现：简体中文资源正常加载，原 `LabelingWidget.tr("File")` 返回“文件”，派生 `TaskLabelingWidget.tr("File")` 返回英文。任务窗口和 OBB/SEG 画布现显式复用上游翻译上下文。新增真实窗口回归，覆盖 OBB/SEG/native 中文菜单、画布提示、缺失译文回退及后续英文启动；双任务扩展测试 21 项、原画布测试 82 项通过。

语言切换沿用上游重启生效流程，不需要重置用户配置。可用 `python -B scripts/smoke_startup.py --task obb --language zh_CN` 和 `--task seg --language zh_CN` 验证真实 CLI 的中文资源加载及界面文本；安装包验证时加 `--installed` 并将 `PYTHONPATH` 指向隔离安装目录。

## 0.1.3 验证记录

验证日期：2026-09-22。环境：Windows、64 位 Python 3.12.14、现有 X-AnyLabeling 运行依赖。界面测试使用 Qt offscreen 和临时数据/设置，不修改用户 Data。

## 已通过

| 验证项 | 结果 |
| --- | --- |
| 双任务扩展测试 | 20 / 20 |
| 原画布测试 tests/test_canvas | 82 / 82 |
| 原标注逻辑测试 tests/test_labeling | 97 / 97 |
| 属性文件搜索测试 | 7 / 7 |
| 源码 OBB / SEG 真实 CLI 启动、加载、保存 | 两种任务均通过 |
| wheel 构建、本地安装、脱离源码目录启动 | 两种任务均通过 |
| AI 服务源文件比对 | 275 个非缓存/非 build 文件与基线一致 |
| Shape 文件比对 | SHA-256 与基线一致 |

以上四组单元/界面回归合计 206 项。0.1.1 新增真实鼠标事件回归，覆盖悬停预览、点击后移出、悬停其他对象、列表选择、空白取消及 AI 事件绕过；同时验证 XML 样式/路径/精度、数值零保留及无属性类别不显示编辑框。0.1.2 进一步验证 OBB/SEG 保存均不生成 `.xlabel_plus`，且人为放置的旧辅助文件不会被读取或改写。0.1.3 新增 SEG 类别文字几何锚定与画布边缘避让测试；原 Canvas 仅增加默认无行为的布局扩展点，native 仍走原布局。原标注测试中，仅将三个测试文件的固定 `/tmp` 路径、Windows 临时文件锁问题改为可移植测试夹具；未为通过测试修改对应 AI/视频业务模块。部分上游负向测试会打印预期 ERROR/WARNING，以及已有 ResourceWarning；以 unittest 最终结果为准。

## 现有业务数据全量往返

| 任务 | 文件数 | 图形数 | 空标注文件 |
| --- | --- | --- | --- |
| DET / OBB XML | 646 | 4,445 | 77 |
| SEG JSON | 1,220 | 7,647 | 0 |

校验支持直接格式往返及经过原生 `Shape.load_from_dict()` / `to_dict()` 的往返。0.1.1 按最新要求对 XML 的预期结果先删除空 extra，再按 LabelImg2 的 4/6 位精度规范化，然后比较全部 object 节点，并核对完整图片路径、文件名、尺寸及无声明输出；非空 extra 和原几何方向保留。JSON 仍比较完整解析后的数据。所有写入都在系统临时目录，逐文件比对源 SHA-256，原始 Data 未被改写。

## 复现

在已安装运行依赖的本项目根目录：

```powershell
python -B -m unittest discover -s tests -p test_xlabel_plus.py -v
$env:QT_QPA_PLATFORM = 'offscreen'
$env:QT_QPA_FONTDIR = Join-Path $env:WINDIR 'Fonts'
python -B -m unittest discover -s tests/test_canvas -q
python -B -m unittest discover -s tests/test_labeling -q
python -B -m unittest discover -s tests/test_utils -p test_file_search.py -q
python -B scripts/verify_task_data.py --data-root "D:\Datasets\Data"
python -B scripts/verify_task_data.py --data-root "D:\Datasets\Data" --through-shape
python -B scripts/smoke_startup.py --task obb
python -B scripts/smoke_startup.py --task seg
```

数据校验脚本预期 Data 下有 det/seg 两个子目录。没有数据时显式报错，不把空目录视为通过。使用 Python 默认模式，不要加 `-O`，以保留脚本断言。

上述 Qt 环境变量只用于无界面测试；日常打开软件请使用新终端，避免沿用 offscreen 设置而看不到窗口。

wheel 验证先复制到排除 `__pycache__`、build、dist 的临时源码目录，再使用 `pip wheel 临时源码 --no-deps --no-build-isolation --wheel-dir dist` 和 `pip install --no-deps --no-index --target 临时安装目录 ...whl`，最后运行 `scripts/smoke_startup.py --installed --task obb/seg`。0.1.3 wheel 已检查不含 pyc/缓存，且保留模型清单引用的配置文件；输出模块路径确认为安装副本而非源码。`--no-deps` 是因为本次环境已具备依赖，不是目标机器首次安装的推荐方式。

新增测试还覆盖：主文件原子提交失败时保留旧文件、不生成额外状态目录、忽略人为放置的旧辅助文件、保存不兼容图形不覆盖旧文件、属性只选中不写盘、属性撤销、AI 提示点不受手工工具过滤、批量追加/替换、None 推理结果不覆盖、中文/空格路径、直接打开 XML、任务选择/取消及类别隔离。

## 未验证与边界

- 未下载并遍历所有模型权重，没有声称每种模型或实际 GPU 推理均已验证。本次验证了真实模型管理器构造、AI 提示通路及模拟结果的单图/批量存储接入；真实模型精度、CUDA 和远程服务器需在目标环境测试。
- wheel 启动在本机另一安装目录验证，运行依赖复用现有环境；未在另一台干净 Windows 实机上重装全部依赖。可移植设计与脚本已提供，不等于所有驱动组合的保证。
- 未完成所有上游测试集。尝试完整 tests/test_utils 时，三个 pytest 测试模块因当前环境未安装 pytest 无法导入；与修改相关的 file_search 七项已单独通过。可安装 dev 依赖后另行开展上游完整测试。
- 没有提供跨进程同时写同一图片的合并保护。XML/Labelme JSON 是唯一交付及持久化文件；不生成额外状态 JSON。

建议正式使用前，复制一个小批次，在目标 Windows 上用实际常用模型完成“人工绘制 → AI 单图 → AI 批量 → extra 修改 → 保存 → 重开”验收，再用于正式数据。

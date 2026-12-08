# X-AnyLabeling 快捷键中文说明

> 基于你当前配置文件中的 `shortcuts` 整理。  
> `Ctrl / Shift / Alt` 表示组合键；部分快捷键只有在对应工具或标注模式下才生效。

---

## 1. 文件与图片操作

| 功能 | 快捷键 | 说明 |
|---|---|---|
| 打开文件 | `Ctrl + I` | 打开单张图片或标注文件 |
| 打开文件夹 | `Ctrl + U` | 打开图片目录 |
| 打开视频 | `Ctrl + O` | 打开视频文件 |
| 保存 | `Ctrl + S` | 保存当前标注 |
| 另存为 | `Ctrl + Shift + S` | 将当前标注另存 |
| 关闭当前文件 | `Ctrl + W` | 关闭当前图片/文件 |
| 删除当前文件 | `Ctrl + Delete` | 删除当前文件 |
| 删除当前图片文件 | `Ctrl + Shift + Delete` | 删除当前图片 |
| 退出程序 | `Ctrl + Q` | 退出 X-AnyLabeling |

---

## 2. 图片切换与检查

| 功能 | 快捷键 | 说明 |
|---|---|---|
| 上一张 | `A` | 打开上一张图片 |
| 下一张 | `D` | 打开下一张图片 |
| 上一张未检查图片 | `Ctrl + Shift + A` | 跳转到上一张未检查图片 |
| 下一张未检查图片 | `Ctrl + Shift + D` | 跳转到下一张未检查图片 |
| 标记/取消当前图片已检查 | `Ctrl + Alt + K` | 切换当前标注的检查状态 |

---

## 3. 创建标注

| 功能 | 快捷键 | 说明 |
|---|---|---|
| 创建多边形 | `P` | Polygon 多边形标注 |
| 创建矩形框 | `R` | Rectangle 矩形框 |
| 创建旋转框 | `O` | Rotation 旋转矩形框 / OBB |
| 创建四边形 | `T` | Quadrilateral 四边形 |
| 创建点 | `Shift + P` | Point 点标注 |
| 创建线 | `Shift + L` | Line 线段 |
| 创建折线 | `Shift + S` | LineStrip 折线 |
| 创建圆 | `Shift + C` | Circle 圆形标注 |
| 创建长方体 | `Ctrl + R` | Cuboid 立方体/长方体标注 |
| 创建画笔多边形 | `Ctrl + N` | Brush Polygon 画笔区域 |
| 创建魔术棒标注 | `Shift + W` | 使用 Magic Wand 自动选区 |

---

## 4. 标注编辑

| 功能 | 快捷键 | 说明 |
|---|---|---|
| 编辑形状 | `Alt + S` | 进入形状编辑模式 |
| 编辑多边形 | `Ctrl + J` | 编辑当前多边形 |
| 编辑标签 | `Ctrl + E` | 修改当前目标类别 |
| 编辑标签列表 | `Alt + L` | 打开标签管理/编辑 |
| 编辑 Group ID | `Alt + G` | 修改当前目标 Group ID |
| 编辑数字快捷键 | `Alt + D` | 配置类别数字快捷键 |
| 添加点到边 | `Ctrl + Shift + P` | 在多边形边上增加顶点 |
| 删除选中顶点 | `Backspace` | 删除当前选中的顶点 |
| 撤销最后一个点 | `Ctrl + Z` | 绘制过程中撤销最后一个点 |
| 撤销 | `Ctrl + Z` | 撤销最近操作 |
| 删除标注 | `Delete` | 删除选中的标注对象 |
| 复制标注 | `Ctrl + C` | 复制当前标注 |
| 粘贴标注 | `Ctrl + V` | 粘贴复制的标注 |
| 复制一份标注 | `Ctrl + D` | Duplicate，快速复制当前标注 |
| 合并选中形状 | `Ctrl + Shift + M` | Union，多形状合并 |
| 组合选中形状 | `G` | 将多个目标设置为同一组 |
| 取消组合 | `U` | 解除分组 |
| 画笔编辑模式 | `Shift + B` | 切换 Brush 编辑模式 |

> 注意：`Ctrl + Z` 同时配置给了“撤销”和“撤销最后一个点”，程序会根据当前状态自动决定具体行为。

---

## 5. 标签与属性

| 功能 | 快捷键 | 说明 |
|---|---|---|
| 显示/隐藏标签名 | `Ctrl + L` | 控制类别文字显示 |
| 显示属性 | `Ctrl + Shift + L` | 显示标注属性 |
| 循环选择标签 | `Ctrl + Shift + C` | 在标签类别间循环选择 |
| 循环浏览标签 | `Ctrl + Shift + N` | 依次切换标签 |
| 自动使用上一个标签 | `Ctrl + Y` | 开关“沿用上一目标类别” |
| 自动使用上一个 Group ID | `Ctrl + Shift + G` | 开关“沿用上一 Group ID” |
| 保持上一张标注模式 | `Ctrl + P` | 切换 Keep Previous 模式 |

---

## 6. 显示与隐藏

| 功能 | 快捷键 | 说明 |
|---|---|---|
| 显示/隐藏所有形状 | `Ctrl + H` | 控制标注框整体显示 |
| 隐藏选中标注 | `S` | 隐藏当前选中的标注 |
| 显示隐藏标注 | `W` | 恢复显示被隐藏的标注 |
| 显示/隐藏 Mask | `Ctrl + M` | 控制分割 Mask 显示 |
| 显示/隐藏文本 | `Ctrl + T` | 控制文本信息显示 |
| 显示 Linking | `Ctrl + K` | 显示目标关联关系 |
| 显示 Overview | `Ctrl + G` | 打开总览 |
| 显示 Navigator | `F9` | 打开导航器 |
| 对比视图 | `Ctrl + Alt + C` | 打开/关闭 Compare View |
| 图片 Tags | `Ctrl + Shift + T` | 显示/隐藏图片标签 |

---

## 7. 缩放与画面适配

| 功能 | 快捷键 | 说明 |
|---|---|---|
| 放大 | `Ctrl + +` | 放大图片 |
| 缩小 | `Ctrl + -` | 缩小图片 |
| 原始尺寸 | `Ctrl + =` | 恢复 100% 原始缩放 |
| 适应窗口 | `Ctrl + F` | 图片完整适配当前窗口 |
| 适应宽度 | `Ctrl + Shift + F` | 按窗口宽度适配 |

---

## 8. 自动标注 / AI 辅助

| 功能 | 快捷键 | 说明 |
|---|---|---|
| 自动标注 | `Ctrl + A` | 打开/进入自动标注 |
| 自动运行 | `Ctrl + B` | 自动运行当前标注流程 |
| 执行自动标注模型 | `I` | Run 自动标注 |
| 添加正向点 | `Q` | AI 自动标注中添加正向提示点 |
| 删除提示点 | `E` | AI 自动标注中删除提示点 |
| 清除提示 | `B` | 清除当前自动标注提示 |
| 完成当前目标 | `F` | 完成当前自动标注对象 |

---

## 9. 内置工具

| 功能 | 快捷键 | 说明 |
|---|---|---|
| Chatbot | `Ctrl + 1` | 打开聊天工具 |
| VQA | `Ctrl + 2` | 打开视觉问答工具 |
| Image Classifier | `Ctrl + 3` | 打开图片分类工具 |
| PaddleOCR | `Ctrl + 4` | 打开 OCR 工具 |
| Video Classifier | `Ctrl + 5` | 打开视频分类工具 |
| Settings | `Ctrl + 0` | 打开设置 |

---

## 10. 对你做 APA 鱼眼标注最常用的快捷键

如果主要做 **目标检测 / OBB / 分割标注**，建议优先记住：

| 快捷键 | 用途 |
|---|---|
| `A / D` | 上一张 / 下一张 |
| `R` | 矩形框 |
| `O` | 旋转框 OBB |
| `P` | 多边形 |
| `Ctrl + S` | 保存 |
| `Delete` | 删除目标 |
| `Ctrl + D` | 复制目标 |
| `Ctrl + E` | 修改类别 |
| `Ctrl + Z` | 撤销 |
| `Ctrl + Y` | 自动沿用上一个类别 |
| `Ctrl + P` | Keep Previous 模式 |
| `Ctrl + F` | 图片适应窗口 |
| `Ctrl + + / -` | 放大 / 缩小 |

---

## 11. 当前配置中几个值得注意的选项

```yaml
auto_highlight_shape: true
```

鼠标经过标注时自动高亮。

```yaml
auto_save: false
```

当前**不会自动保存**，需要使用 `Ctrl + S`。

```yaml
auto_switch_to_edit_mode: true
```

创建完目标后自动切换到编辑状态。

```yaml
auto_use_last_label: false
```

默认不会自动沿用上一次类别，可通过 `Ctrl + Y` 开关。

```yaml
keep_prev: false
```

默认不开启继承上一张图片标注，可通过 `Ctrl + P` 开关。

```yaml
show_attributes: true
```

显示目标属性。

```yaml
show_labels: true
show_shapes: true
show_texts: true
```

默认显示类别、标注形状和文本信息。

```yaml
shape:
  line_width: 4
  point_size: 10
```

当前标注框线宽为 `4`，顶点大小为 `10`。

---

## 推荐记忆组合

日常标注时可以只先记这一组：

```text
A / D           上一张 / 下一张
R               矩形框
O               旋转框
P               多边形
Ctrl + S        保存
Ctrl + Z        撤销
Delete          删除
Ctrl + D        复制目标
Ctrl + E        修改类别
Ctrl + Y        沿用上一类别
Ctrl + P        Keep Previous
Ctrl + F        适应窗口
```

对于 APA 鱼眼目标检测/OBB 标注，这一组基本已经覆盖大部分高频操作。

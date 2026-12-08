"""Task UI atop the unchanged X-AnyLabeling canvas and model panel."""

import copy
import html
import json
from importlib.resources import files
from pathlib import Path

from PyQt6 import QtCore, QtWidgets
from PyQt6.QtCore import Qt

from anylabeling.views.labeling.label_file import LabelFileError
from anylabeling.views.labeling.label_widget import LabelingWidget, _format_label_list_text
from anylabeling.views.labeling.shape import Shape
from .formats import MARKS, clean_extra, extra_value, normalize_shapes
from .label_dialog import TaskLabelDialog
from .labels import TaskLabelPolicy
from .slideshow import ReviewSlideshow
from .storage import TaskStorage


class TaskLabelingWidget(LabelingWidget):
    label_dialog_class = TaskLabelDialog

    @staticmethod
    def tr(source_text, disambiguation=None, n=-1):
        # QObject.tr uses the runtime subclass name, but inherited UI strings
        # are catalogued under LabelingWidget in the upstream translations.
        return QtCore.QCoreApplication.translate(
            "LabelingWidget", source_text, disambiguation, n
        )

    def __init__(self, parent=None, config=None, **kwargs):
        self.task = config["xlabel_task"]
        if self.task in {"obb", "seg"}:
            from .canvas import ObbCanvas, SegCanvas

            self.canvas_class = ObbCanvas if self.task == "obb" else SegCanvas
        self._task_ready = False
        self._task_loading = False
        self._review_loading = False
        self.slideshow = None
        config = copy.deepcopy(config)
        config_file = config.get("xlabel_task_config")
        if config_file:
            profiles = json.loads(Path(config_file).read_text(encoding="utf-8-sig"))
        else:
            profiles = json.loads(files("anylabeling.configs").joinpath("xlabel_plus_tasks.json").read_text(encoding="utf-8"))
        self.profile = profiles[self.task]
        if config.get("xlabel_labels_override") is not None:
            raise ValueError("OBB/SEG 类别只由任务配置文件管理，请使用 --task-config。")
        self.label_policy = TaskLabelPolicy(
            self.task, self.profile.get("labels"), config_file or "xlabel_plus_tasks.json"
        )
        self.task_storage = TaskStorage(self.task, self.label_policy)
        config["labels"] = list(self.label_policy.labels)
        config["validate_label"] = "exact"
        kwargs.update(output=None, output_file=None, output_dir=None)
        super().__init__(parent, config=config, **kwargs)
        self.slideshow = ReviewSlideshow(self)
        self.label_instruction.parentWidget().layout().insertWidget(1, self.slideshow)
        self.attributes = {label: {"extra": self.profile.get("extra_options", ["", "0", "1"])}
                           for label in self.profile.get("extra_labels", [])}
        self._task_ready = True
        self._configure_task_ui()
        self.canvas.create_mode = self.default_shape

    @property
    def default_shape(self):
        return "rotation" if self.task == "obb" else "polygon"

    def _configure_task_ui(self):
        # QAction objects, shortcuts, canvas and auto_labeling_widget are reused.
        allowed = {"create_rotation_mode"} if self.task == "obb" else {
            "create_mode", "create_point_mode", "create_brush_polygon_mode", "create_magic_wand_mode"
        }
        for name in (
            "create_mode", "create_point_mode", "create_brush_polygon_mode", "create_magic_wand_mode",
            "create_rectangle_mode", "create_rotation_mode", "create_quadrilateral_mode",
            "create_circle_mode", "create_line_mode", "create_line_strip_mode", "create_cuboid_mode",
        ):
            action = getattr(self.actions, name)
            action.setVisible(name in allowed)
        if self.task == "obb":
            self.actions.edit_brush_mode.setVisible(False)
        self.actions.change_output_dir.setVisible(False)
        self.actions.save_as.setVisible(False)
        # Review state has no representation in the required XML/Labelme JSON.
        for name in ("toggle_annotation_checked", "open_next_unchecked_image",
                     "open_prev_unchecked_image"):
            getattr(self.actions, name).setVisible(False)
        # Upstream bulk conversion/management tools assume native JSON on disk.
        # Keep them intact and accessible via --task native, outside task profiles.
        for menu in (self.menus.export, self.menus.train):
            menu.menuAction().setVisible(False)
        for action in self.menus.upload.actions():
            action.setVisible(False)
        self.menus.upload.menuAction().setVisible(False)
        # Hidden actions can still have shortcuts; disable class-changing ones.
        self.actions.upload_label_classes_file.setEnabled(False)
        self.actions.label_manager.setEnabled(False)
        for action in self.menus.tool.actions():
            action.setVisible(False)
        self.menus.tool.menuAction().setVisible(False)
        self.description_dock.parentWidget().hide()
        self.flag_dock.hide()
        # Upstream ToolBar is a QFrame, so QAction visibility alone does not
        # hide its manually-created QToolButtons.
        for button in self.tools.findChildren(QtWidgets.QToolButton):
            action = button.defaultAction()
            if action is not None:
                button.setVisible(action.isVisible())
        self.tools.setMinimumHeight(self.tools.sizeHint().height())
        if self.task == "seg":
            self.shape_attributes.hide()
            self.scroll_area.hide()
        else:
            self.shape_attributes.setText("对象属性 · extra")
        self.update_labeling_instruction()

    def update_labeling_instruction(self):
        super().update_labeling_instruction()
        if not self._task_ready:
            return
        tip = ("OBB · images → labels/*.xml · 旋转框 O" if self.task == "obb"
               else "SEG · images/*.json · 多边形 P / 点 Shift+P / 按住 S 吸附")
        # Preserve the original instruction widget and its shortcut descriptions.
        self.setToolTip(tip)
        self.parent.parent.statusBar().showMessage(tip)

    def get_labeling_instruction(self):
        from anylabeling.services.auto_labeling.types import AutoLabelingMode

        ai = getattr(self, "auto_labeling_widget", None)
        if ai and ai.auto_labeling_mode != AutoLabelingMode.NONE:
            return super().get_labeling_instruction()
        keys = self._config["shortcuts"]
        names = [("旋转框", "create_rotation")] if self.task == "obb" else [
            ("多边形", "create_polygon"), ("点", "create_point")
        ]
        names += [("上一张", "open_prev"), ("下一张", "open_next"), ("保存", "save")]
        tips = [
            f"{label} {self._format_instruction_shortcut(keys.get(key))}" for label, key in names
        ]
        if self.task == "seg":
            tips.insert(2, "按住 <b>S</b> 吸附")
        return f"<b>{self.task.upper()}</b> | " + " · ".join(tips)

    def update_progress_title(self):
        super().update_progress_title()
        window = self.parent.parent
        title = window.windowTitle().replace("X-AnyLabeling", "XLabel_plus")
        suffix = f" · {self.task.upper()}"
        window.setWindowTitle(title if title.endswith(suffix) else title + suffix)

    def toggle_draw_mode(self, edit=True, create_mode="rectangle", disable_auto_labeling=True, **kwargs):
        if self.slideshow and not edit and not self._task_loading:
            self.slideshow.pause()
        # AI point/rectangle prompts bypass the manual-tool preference.
        if disable_auto_labeling and not edit:
            allowed = {"rotation"} if self.task == "obb" else {"polygon", "point"}
            if create_mode not in allowed:
                create_mode = self.default_shape
        super().toggle_draw_mode(edit, create_mode, disable_auto_labeling, **kwargs)

    def _resolve_label_load(self, filename):
        return self.task_storage.path(filename), str(Path(filename).parent), self.task_storage.label_class

    def load_file(self, filename=None, *, review=False):
        if self.slideshow and not review:
            self.slideshow.pause()
        self._review_loading = review
        try:
            return self._load_task_file(filename, review=review)
        finally:
            self._review_loading = False
            if self.slideshow and not review:
                self.slideshow.refresh()

    def _load_task_file(self, filename, *, review):
        filename = filename or self.filename
        if not filename:
            return False
        path = Path(filename)
        if path.suffix.lower() in {".xml", ".json"}:
            try:
                if path.suffix.lower() != self.task_storage.label_class.suffix:
                    raise ValueError("标注格式与当前任务不匹配，请重新选择任务。")
                label = self.task_storage.label_class(str(path))
                filename = label.image_path
            except (LabelFileError, ValueError) as exc:
                self.error_message("读取失败", html.escape(str(exc)))
                return False
        try:
            self.task_storage.path(filename)
        except ValueError as exc:
            self.error_message("目录不符合任务规则", str(exc))
            return False
        self._task_loading = True
        loaded = False
        try:
            loaded = super().load_file(str(filename), review=review)
            return loaded
        finally:
            self._task_loading = False
            if self._task_ready:
                self._configure_task_ui()
                self._refresh_attribute_summaries()
            if loaded:
                unknown = self.label_policy.unknown_labels(
                    [shape.to_dict() for shape in self.canvas.shapes]
                )
                if unknown:
                    self.status(self.label_policy.error_message(unknown), 15000)

    def error_message(self, title, message):
        if not self._review_loading:
            return super().error_message(title, message)

    def may_continue(self):
        if self.slideshow:
            self.slideshow.pause()
        return super().may_continue()

    def close_file(self, _value=False):
        super().close_file(_value)
        if self.slideshow and self.filename is None:
            self.slideshow.reset()

    def open_file(self, _value=False):
        if not self.may_continue():
            return
        suffix = self.task_storage.label_class.suffix
        filename, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "打开图片或标注", self.current_path(),
            f"Images / annotations (*.jpg *.jpeg *.png *.bmp *.tif *.tiff *.webp *{suffix});;All files (*)",
        )
        if filename:
            self.load_file(filename)

    def import_image_folder(self, dirpath, pattern=None, load=True):
        if dirpath and (Path(dirpath) / "images").is_dir():
            dirpath = str(Path(dirpath) / "images")
        # Attribute search is JSON-specific upstream. Task filter uses real codecs.
        result = super().import_image_folder(dirpath, pattern, load)
        if self.slideshow:
            self.slideshow.reset()
        return result

    def _create_file_list_item(self, file, label_file):
        try:
            path = self.task_storage.path(file)
        except ValueError:
            path = ""
        item = super()._create_file_list_item(file, path)
        item.setCheckState(Qt.CheckState.Checked if path and Path(path).is_file() else Qt.CheckState.Unchecked)
        return item

    def _label_file_checked(self, label_file):
        return False

    def get_label_file(self):
        return self.task_storage.path(self.image_path or self.filename)

    def get_label_file_list(self):
        images = self.image_list or ([self.image_path] if self.image_path else [])
        return [self.task_storage.path(p) for p in images if Path(self.task_storage.path(p)).is_file()]

    def get_image_file(self):
        return self.image_path

    def set_dirty(self):
        if self._task_loading:
            return
        if self.slideshow:
            self.slideshow.pause("当前图片已编辑")
        self.dirty = True
        self.actions.save.setEnabled(True)
        self.actions.undo.setEnabled(self.canvas.is_shape_restorable)
        self._refresh_attribute_summaries()
        if self._config["auto_save"] and self.image_path:
            if self.save_labels(self.get_label_file()):
                self.set_clean()
        if hasattr(self, "navigator_dialog") and self.navigator_dialog.isVisible():
            self.update_navigator_shapes()
        self.update_progress_title()

    def save_labels(self, filename):
        try:
            target = self.get_label_file()
            if Path(filename).absolute() != Path(target).absolute():
                raise ValueError("任务输出位置固定，请使用当前图片对应的标注路径。")
            label = self.task_storage.label_class()
            shapes = [item.shape().to_dict() for item in self.label_list if item.shape().label not in MARKS]
            self.task_storage.validate_shapes(shapes)
            flags = {self.flag_widget.item(i).text(): self.flag_widget.item(i).checkState() == Qt.CheckState.Checked
                     for i in range(self.flag_widget.count())}
            label.save(filename=target, shapes=shapes, image_path=Path(self.image_path).name,
                       image_height=self.image.height(), image_width=self.image.width(),
                       image_data=self.image_data if self._config["store_data"] and self.task == "seg" else None,
                       other_data=self.other_data, flags=flags)
            self.label_file = label
            item = self._current_file_item()
            if item:
                item.setCheckState(Qt.CheckState.Checked)
                self._set_file_item_checked(item, self._annotation_checked())
            return True
        except (LabelFileError, ValueError, OSError) as exc:
            self.dirty = True
            self.actions.save.setEnabled(True)
            self.error_message("保存失败", html.escape(str(exc)))
            return False

    def save_file(self, _value=False):
        if self.image_path:
            self._save_file(self.get_label_file())

    def save_file_as(self, _value=False):
        self.save_file()

    def save_file_dialog(self):
        return self.get_label_file()

    def change_output_dir_dialog(self, _value=False):
        self.status("OBB 保存到同级 labels；SEG 保存到 images。", 5000)

    def save_attributes(self, _shapes):
        self.set_dirty()
        return not self.dirty

    def reset_attribute(self, text, shape):
        # Never insert an empty/default extra. Relabeling a car as e.g. column
        # must not transfer a class-specific attribute to that new class.
        if text not in self.attributes:
            shape.attributes.pop("extra", None)
        clean_extra(shape.attributes)
        return text

    def hide_attributes_panel(self):
        super().hide_attributes_panel()
        if hasattr(self, "shape_attributes"):
            self.shape_attributes.hide()

    def update_attributes(self, shape_index):
        if self.task != "obb" or not (0 <= shape_index < len(self.canvas.shapes)):
            self.hide_attributes_panel()
            return
        shape = self.canvas.shapes[shape_index]
        if shape.label in MARKS or (shape.label not in self.attributes
                                   and extra_value(shape.attributes.get("extra")) is None):
            self.hide_attributes_panel()
            return
        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        title = QtWidgets.QLabel(f"{shape.label} · extra")
        combo = QtWidgets.QComboBox()
        combo.addItem("", None)
        combo.setToolTip("可留空；留空时不显示属性文字，也不向 XML 写入 extra。")
        for option in self.profile.get("extra_options", ["", "0", "1"]):
            if extra_value(option) is not None:
                combo.addItem(str(option), str(option))
        value = extra_value(shape.attributes.get("extra"))
        if value is not None and combo.findData(value) < 0:
            combo.addItem(str(value), value)
        combo.setCurrentIndex(max(0, combo.findData(value)))

        def changed(index):
            if shape not in self.canvas.shapes:
                return
            value = combo.itemData(index)
            if value is None:
                shape.attributes.pop("extra", None)
            else:
                shape.attributes["extra"] = value
            self.canvas.store_shapes()
            self.set_dirty()
            self.canvas.update()

        combo.currentIndexChanged.connect(changed)
        self.grid_layout.addWidget(title, 0, 0)
        self.grid_layout.addWidget(combo, 1, 0)
        self.shape_attributes.show()
        self.show_attributes_panel()

    def _refresh_attribute_summaries(self):
        if not hasattr(self, "label_list") or self.task != "obb":
            return
        with QtCore.QSignalBlocker(self.label_list.model()):
            for item in self.label_list:
                shape = item.shape()
                text = _format_label_list_text(shape.label, shape.group_id)
                clean_extra(shape.attributes)
                value = extra_value(shape.attributes.get("extra"))
                if value is not None:
                    text += " &nbsp; [extra=" + html.escape(value) + "]"
                item.setText(text)

    def validate_label(self, label):
        # AI prompts are transient internal shapes, never business classes.
        return self.label_policy.allows(label) or label in MARKS

    def create_digit_mode(self, digit_num):
        shortcut = (self.drawing_digit_shortcuts or {}).get(digit_num)
        if shortcut and not self.label_policy.allows(shortcut.get("label", "object")):
            self.error_message(
                "快捷键类别未配置",
                html.escape(self.label_policy.error_message([shortcut.get("label", "object")])),
            )
            return
        super().create_digit_mode(digit_num)

    def load_labels(self, labels, clear_existing=True):
        super().load_labels(list(self.label_policy.labels), clear_existing)

    def _get_rgb_by_label(self, label, skip_label_info=False):
        if not self.label_policy.allows(label) and label not in {"AUTOLABEL_ADD", "AUTOLABEL_REMOVE"}:
            # Upstream auto-color allocation adds unknown labels to the list.
            return tuple(self._config["shape"]["line_color"][:3])
        return super()._get_rgb_by_label(label, skip_label_info)

    def add_label(self, shape, **kwargs):
        if self.task == "obb":
            clean_extra(shape.attributes)
        super().add_label(shape, **kwargs)
        if not self.label_policy.allows(shape.label):
            self.unique_label_list.remove_items_by_label(shape.label)
            if shape.label not in MARKS:
                item = self.label_list.find_item_by_shape(shape)
                item.setToolTip(self.label_policy.error_message([shape.label]))
        if self._task_ready:
            self._refresh_attribute_summaries()

    def new_shapes_from_auto_labeling(self, result):
        if result is None:
            return
        try:
            self.task_storage.validate_shapes([s.to_dict() for s in self.canvas.shapes])
            self.task_storage.validate_shapes([s.to_dict() for s in result.shapes])
        except ValueError as exc:
            self.error_message("AI 类别不符合配置", html.escape(str(exc)))
            return
        # Copy only the envelope; preserve upstream transient point prompts and IDs.
        adapted = copy.copy(result)
        adapted.shapes = []
        for shape in result.shapes:
            if shape.label not in MARKS:
                kind = shape.shape_type
                if kind == "rectangle" or (self.task == "seg" and kind in {"rotation", "quadrilateral"}):
                    shape = Shape().load_from_dict(normalize_shapes([shape.to_dict()], self.task)[0])
            adapted.shapes.append(shape)
        super().new_shapes_from_auto_labeling(adapted)

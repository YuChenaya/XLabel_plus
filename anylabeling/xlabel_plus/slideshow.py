"""OBB 和 SEG 标注核验轮播。"""

from pathlib import Path

from PyQt6 import QtCore, QtWidgets
from PyQt6.QtCore import Qt

from .formats import MARKS


def detection_dwell_ms(boxes):
    if boxes <= 1:
        return 500
    if boxes <= 4:
        return 1000
    if boxes <= 9:
        return 1500
    if boxes <= 15:
        return 2000
    return 3000


def segmentation_dwell_ms(polygon_sizes, points):
    score = points + sum(3 + (max(0, size - 12) + 11) // 12 for size in polygon_sizes)
    if score <= 1:
        return 500
    if score <= 4:
        return 1000
    if score <= 8:
        return 1500
    if score <= 14:
        return 2000
    return 3000


class ReviewSlideshow(QtWidgets.QWidget):
    def __init__(self, view):
        super().__init__(view)
        self.view = view
        self.state = "idle"
        self.reason = ""
        self.files = []
        self.positions = {}
        self.index = 0

        self.timer = QtCore.QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self._advance)

        self.button = QtWidgets.QPushButton(self)
        self.button.clicked.connect(self._toggle_playback)
        self.timing = QtWidgets.QComboBox(self)
        self.timing.addItem("固定时长", "fixed")
        self.timing.addItem("按标注自适应", "adaptive")
        self.timing.currentIndexChanged.connect(self.refresh)
        self.seconds = QtWidgets.QDoubleSpinBox(self)
        self.seconds.setRange(0.1, 3600)
        self.seconds.setSingleStep(0.1)
        self.seconds.setValue(2.0)
        self.seconds.setSuffix(" 秒/张")
        self.seconds.setKeyboardTracking(False)
        self.seconds.valueChanged.connect(self.refresh)
        self.status = QtWidgets.QLabel(self)
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)

        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.button)
        layout.addWidget(self.timing)
        layout.addWidget(self.seconds)
        layout.addWidget(self.status, 1)
        view.canvas.installEventFilter(self)
        view.auto_labeling_widget.model_manager.prediction_started.connect(
            lambda: self.pause("模型推理已开始")
        )
        self.refresh()

    def eventFilter(self, obj, event):
        if obj is self.view.canvas and event.type() == QtCore.QEvent.Type.MouseButtonPress:
            self.pause()
        return super().eventFilter(obj, event)

    def refresh(self):
        playing = self.state == "playing"
        self.button.setText({
            "idle": "开始轮播", "playing": "暂停轮播", "paused": "继续轮播", "finished": "从头播放"
        }[self.state])
        self.button.setEnabled(playing or self.view.file_list_widget.count() > 0)
        self.timing.setEnabled(not playing)
        self.seconds.setEnabled(not playing)
        self.seconds.setVisible(self.timing.currentData() == "fixed")

        fields = []
        filename = self.view.filename
        if filename and self.view.canvas.isEnabled():
            if filename in self.positions:
                fields.append(f"{self.positions[filename] + 1} / {len(self.files)}")
            elif filename in self.view.fn_to_index:
                fields.append(f"{self.view.fn_to_index[filename] + 1} / {self.view.file_list_widget.count()}")
            description, interval = self._frame_timing()
            fields.extend((description, f"停留 {interval / 1000:g} 秒"))
        if self.reason:
            fields.append(self.reason)
        elif self.state == "paused":
            fields.append("已暂停")
        elif self.state == "finished":
            fields.append("播放完成")
        self.status.setText(" · ".join(fields))

    def reset(self):
        self.timer.stop()
        self.state = "idle"
        self.reason = ""
        self.files = []
        self.positions = {}
        self.index = 0
        self.refresh()

    def pause(self, reason=""):
        if self.state == "playing":
            self.timer.stop()
            self.state = "paused"
            self.reason = reason
            self.refresh()

    def _frame_timing(self):
        if self.view.label_file is None:
            description, adaptive_ms = "缺少标注", 2000
        else:
            shapes = [shape for shape in self.view.canvas.shapes if shape.label not in MARKS]
            if self.view.task == "obb":
                boxes = sum(shape.shape_type in {"rotation", "rectangle"} for shape in shapes)
                description, adaptive_ms = f"{boxes} 个框", detection_dwell_ms(boxes)
            else:
                polygon_sizes = [
                    len(shape.points) - int(len(shape.points) > 1 and shape.points[0] == shape.points[-1])
                    for shape in shapes if shape.shape_type == "polygon"
                ]
                points = sum(shape.shape_type == "point" for shape in shapes)
                description = f"{len(polygon_sizes) + points} 个实例"
                adaptive_ms = segmentation_dwell_ms(polygon_sizes, points)
        if self.timing.currentData() == "fixed":
            return description, round(1000 * self.seconds.value())
        return description, adaptive_ms

    def _block_reason(self):
        canvas = self.view.canvas
        if (
            self.view.dirty or canvas.current is not None or canvas.moving_shape
            or canvas.is_brush_mode or canvas._magic_wand_active
            or self.view.image_tags_widget.mode != "normal"
        ):
            return "请先完成或保存当前编辑"
        if canvas.is_loading or getattr(self.view, "_batch_processing_active", False):
            return "请等待模型推理完成"
        if QtWidgets.QApplication.activeModalWidget() is not None:
            return "请先关闭当前对话框"
        return ""

    def _toggle_playback(self):
        if self.state == "playing":
            self.pause()
            return
        self.reason = self._block_reason()
        if self.reason:
            self.refresh()
            return
        if self.view.file_search.text().strip():
            self.reason = "请先清除文件筛选，再播放整个文件夹"
            self.refresh()
            return

        self.seconds.interpretText()
        filename = self.view.filename
        if self.state == "paused" and self.files and (not filename or filename in self.positions):
            index = self.positions.get(filename, self.index)
        else:
            files = self.view.image_list
            if not files:
                return
            if filename and filename not in files:
                self.reason = "请先打开当前图片所在的文件夹"
                self.refresh()
                return
            folder = Path(filename or files[0]).parent
            self.files = [path for path in files if Path(path).parent == folder]
            self.positions = {path: index for index, path in enumerate(self.files)}
            index = 0

        self.state = "playing"
        self._show_frame(index)

    def _show_frame(self, index):
        reason = self._block_reason()
        if reason:
            self.pause(reason)
            return
        self.index = index
        path = self.files[index]
        if not self.view.load_file(path, review=True):
            self.pause(f"读取图片或标注失败：{Path(path).name}")
            return
        # 在图片和标注加载完成后，才给当前帧计时。
        self.refresh()
        if self.state == "playing":
            self.timer.start(self._frame_timing()[1])

    def _advance(self):
        if self.state != "playing":
            return
        if self.index + 1 >= len(self.files):
            self.state = "finished"
            self.refresh()
            return
        self._show_frame(self.index + 1)

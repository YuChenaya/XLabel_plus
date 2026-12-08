"""Task-specific canvas policies on top of the upstream canvas."""

import math

from PyQt6 import QtCore, QtGui, QtWidgets
from PyQt6.QtCore import Qt

from anylabeling.views.labeling.widgets.canvas import Canvas

from .formats import MARKS


class _TaskCanvas(Canvas):
    @staticmethod
    def tr(source_text, disambiguation=None, n=-1):
        # Preserve the translation context of inherited canvas messages.
        return QtCore.QCoreApplication.translate(
            "Canvas", source_text, disambiguation, n
        )


class SegCanvas(_TaskCanvas):
    """SEG 画布的顶点吸附和类别文字布局。"""

    label_gap = 5
    snap_radius = 20.0

    def __init__(self, *args, **kwargs):
        self._snap_key_held = False
        self._snap_target = None
        super().__init__(*args, **kwargs)

    def _snap_available(self):
        return (
            self._has_valid_pixmap()
            and not self.is_loading
            and not self.is_auto_labeling
            and not self.is_brush_mode
            and not self.is_magic_wand_mode
            and not self._brush_drawing
            and not self._space_pressed
            and not self._space_panning
            and not self._space_pan_suppress_until_release
            and (self.editing() or self.create_mode in {"polygon", "point"})
        )

    def _set_snap_target(self, target):
        if target != self._snap_target:
            self._snap_target = target
            self.update()
        return target

    def _vertex_snap_target(self, pos, modifiers, *, dragging=False):
        if (
            not self._snap_key_held
            or modifiers != Qt.KeyboardModifier.NoModifier
            or not self._snap_available()
        ):
            return self._set_snap_target(None)

        dragged_shape = self.h_shape if dragging else None
        if dragging and (
            dragged_shape is None
            or self.h_vertex is None
            or dragged_shape.locked
            or dragged_shape.shape_type not in {"polygon", "point"}
        ):
            return self._set_snap_target(None)
        if (
            not dragging
            and self.create_mode == "polygon"
            and self.snapping
            and self.current
            and len(self.current) > 1
            and self.close_enough(pos, self.current[0])
        ):
            # 鼠标直接靠近当前多边形的起点时，优先执行原有闭合操作。
            return self._set_snap_target(None)

        nearest = None
        best_distance_sq = (self.snap_radius / self.scale) ** 2
        for shape in self.shapes:
            if (
                shape.shape_type not in {"polygon", "point"}
                or len(shape.points) < (3 if shape.shape_type == "polygon" else 1)
                or shape.label in MARKS
                or shape.mask is not None
                or not shape.visible
                or not self.is_visible(shape)
                or (self._hide_backround and not shape.selected)
            ):
                continue
            for index, point in enumerate(shape.points):
                if shape is dragged_shape and index == self.h_vertex:
                    continue
                if self.out_off_pixmap(point):
                    continue
                offset = point - pos
                distance_sq = offset.x() ** 2 + offset.y() ** 2
                if distance_sq <= best_distance_sq:
                    nearest = point
                    best_distance_sq = distance_sq
        return self._set_snap_target(
            QtCore.QPointF(nearest) if nearest is not None else None
        )

    def _refresh_snap_from_cursor(self, modifiers):
        cursor = self.mapFromGlobal(QtGui.QCursor.pos())
        dragging = self.editing() and (
            self.is_move_editing
            or bool(QtWidgets.QApplication.mouseButtons() & Qt.MouseButton.LeftButton)
        )
        if (
            not self._snap_available()
            or not self.visibleRegion().contains(cursor)
            or not (self.drawing() or dragging)
        ):
            self._set_snap_target(None)
            return
        pos = self.transform_pos(QtCore.QPointF(cursor))
        target = self._vertex_snap_target(pos, modifiers, dragging=dragging)
        self._sync_drawing_line(
            pos if target is None else target, modifiers, snap_to_start=target is None
        )

    def event(self, event):
        if (
            event.type() == QtCore.QEvent.Type.ShortcutOverride
            and event.key() == Qt.Key.Key_S
            and event.modifiers() == Qt.KeyboardModifier.NoModifier
            and self._snap_available()
        ):
            event.accept()
            return True
        return super().event(event)

    def keyPressEvent(self, event):
        key = event.key()
        modifiers = event.modifiers()
        if (
            key == Qt.Key.Key_S
            and modifiers == Qt.KeyboardModifier.NoModifier
            and self._snap_available()
        ):
            if not event.isAutoRepeat():
                self._snap_key_held = True
                self._refresh_snap_from_cursor(modifiers)
            event.accept()
            return
        super().keyPressEvent(event)
        if key == Qt.Key.Key_Escape:
            self._reset_vertex_snap()
        elif self._snap_key_held:
            self._refresh_snap_from_cursor(modifiers)

    def keyReleaseEvent(self, event):
        if event.key() == Qt.Key.Key_S and self._snap_key_held:
            if not event.isAutoRepeat():
                self._reset_vertex_snap()
                self._refresh_snap_from_cursor(event.modifiers())
            event.accept()
            return
        super().keyReleaseEvent(event)
        if self._snap_key_held:
            self._refresh_snap_from_cursor(event.modifiers())

    def mouseReleaseEvent(self, event):
        if self.editing():
            self._set_snap_target(None)
        super().mouseReleaseEvent(event)

    def leaveEvent(self, event):
        self._set_snap_target(None)
        super().leaveEvent(event)

    def focusOutEvent(self, event):
        self._reset_vertex_snap()
        super().focusOutEvent(event)

    def _reset_vertex_snap(self):
        self._snap_key_held = False
        self._set_snap_target(None)

    def set_editing(self, value=True):
        self._reset_vertex_snap()
        super().set_editing(value)

    def load_pixmap(self, pixmap, clear_shapes=True):
        self._reset_vertex_snap()
        super().load_pixmap(pixmap, clear_shapes=clear_shapes)

    def load_shapes(self, shapes, replace=True):
        self._reset_vertex_snap()
        super().load_shapes(shapes, replace=replace)

    def set_shape_visible(self, shape, value):
        if not value:
            self._set_snap_target(None)
        super().set_shape_visible(shape, value)

    def reset_state(self):
        self._reset_vertex_snap()
        super().reset_state()

    def finalise(self):
        self._set_snap_target(None)
        super().finalise()

    def paintEvent(self, event):
        super().paintEvent(event)
        if self._snap_target is None or not self._snap_available():
            return

        # 沿用 LabelmeV2 的品红圆环、黑色外晕和四向刻度，尺寸按屏幕像素计算。
        center = (self._snap_target + self.offset_to_center()) * self.scale
        magenta = QtGui.QColor(255, 0, 255)
        painter = QtGui.QPainter(self)
        try:
            painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
            painter.setPen(QtGui.QPen(QtGui.QColor(0, 0, 0, 180), 4))
            painter.drawEllipse(center, 13.0, 13.0)
            painter.setPen(QtGui.QPen(magenta, 2))
            painter.drawEllipse(center, 12.0, 12.0)
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                painter.drawLine(
                    center + QtCore.QPointF(9 * dx, 9 * dy),
                    center + QtCore.QPointF(19 * dx, 19 * dy),
                )
            painter.setBrush(magenta)
            painter.drawEllipse(center, 2.0, 2.0)
        finally:
            painter.end()

    def _custom_label_layout(
        self,
        shape,
        label_transform,
        rect_width,
        rect_height,
        font_metrics,
        padding_x,
        padding_y,
    ):
        if shape.shape_type not in {"polygon", "point"} or not shape.points:
            return None

        if shape.shape_type == "polygon":
            # A bounding-box corner can be far outside a slanted/concave
            # polygon. Anchor to a real vertex so the class stays attributable.
            source_anchor = min(shape.points, key=lambda p: (p.y(), p.x()))
            gap = self.label_gap
        else:
            source_anchor = shape.points[0]
            gap = max(self.label_gap, int(round(shape.point_size)) + 2)

        anchor = label_transform.map(source_anchor)
        x = anchor.x() + gap
        y = anchor.y() - rect_height - gap

        # Prefer upper-right, then flip around the anchor at a viewport edge.
        if x + rect_width > self.width():
            x = anchor.x() - rect_width - gap
        if y < 0:
            y = anchor.y() + gap

        max_x = max(0, self.width() - rect_width)
        max_y = max(0, self.height() - rect_height)
        left = min(max(0, int(round(x))), max_x)
        top = min(max(0, int(round(y))), max_y)
        rect = QtCore.QRect(left, top, rect_width, rect_height)
        text_pos = QtCore.QPoint(
            left + padding_x,
            top + rect_height - padding_y - font_metrics.descent(),
        )
        return rect, text_pos


class ObbCanvas(_TaskCanvas):
    def _custom_label_layout(
        self, shape, label_transform, rect_width, rect_height,
        font_metrics, padding_x, padding_y,
    ):
        if shape.shape_type != "rotation" or len(shape.points) != 4:
            return None

        # Use a real screen-space corner, independent of XML angle range or
        # corner order. The bounding-box corner can be far from a rotated box.
        corners = [label_transform.map(point) for point in shape.points]
        ordered = sorted(corners, key=lambda p: (p.x() + p.y(), p.y(), p.x()))
        outline = QtGui.QPainterPath()
        outline.addPolygon(QtGui.QPolygonF(corners))
        outline.closeSubpath()
        gap = max(4, math.ceil(shape.point_size / 2) + 2,
                  math.ceil(shape.line_width / 2) + 2)
        # visibleRegion is in widget coordinates and accounts for scrolling.
        visible = QtCore.QRectF(self.visibleRegion().boundingRect())
        if visible.isEmpty():
            visible = QtCore.QRectF(self.rect())

        preferred = None
        chosen = None
        for corner in ordered:
            x, y = corner.x(), corner.y()
            positions = (
                (x, y - rect_height - gap),
                (x - rect_width - gap, y - rect_height - gap),
                (x - rect_width - gap, y),
                (x + gap, y),
                (x, y + gap),
                (x - rect_width - gap, y + gap),
            )
            for left, top in positions:
                rect = QtCore.QRect(round(left), round(top), rect_width, rect_height)
                margin = max(1.0, shape.line_width / 2)
                if outline.intersects(QtCore.QRectF(rect).adjusted(-margin, -margin, margin, margin)):
                    continue
                if preferred is None:
                    preferred = rect
                    # Do not pin an off-screen object's label to the viewport.
                    if not visible.contains(ordered[0]):
                        chosen = rect
                        break
                if visible.contains(QtCore.QRectF(rect)):
                    chosen = rect
                    break
            if chosen is not None:
                break

        # When no outside position fits, allow clipping instead of covering
        # the annotation or separating the label from its anchor.
        rect = chosen if chosen is not None else preferred
        if rect is None:
            return None
        return rect, QtCore.QPoint(
            rect.left() + padding_x,
            rect.top() + rect_height - padding_y - font_metrics.descent(),
        )

    def __init__(self, *args, **kwargs):
        self._explicit_selection = False
        super().__init__(*args, **kwargs)

    def mouseMoveEvent(self, event):
        # Upstream auto-highlight also deselects on hover-out. After a click
        # (or a list selection), keep the actual selection until another click.
        # Temporarily suppress only hover-driven selection, never AI prompts.
        sticky = (self._explicit_selection and self.selected_shapes
                  and self.editing() and not self.is_auto_labeling)
        hovered = self.h_shape_is_hovered
        if sticky:
            self.h_shape_is_hovered = False
        try:
            super().mouseMoveEvent(event)
        finally:
            self.h_shape_is_hovered = hovered

    def mousePressEvent(self, event):
        super().mousePressEvent(event)
        if (self.editing() and not self.is_auto_labeling
                and event.button() in {Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton}):
            self._explicit_selection = bool(self.selected_shapes)

    def select_shapes(self, shapes):
        super().select_shapes(shapes)
        self._explicit_selection = bool(shapes)

    def deselect_shape(self):
        self._explicit_selection = False
        super().deselect_shape()

    def load_shapes(self, shapes, replace=True):
        if replace:
            self._explicit_selection = False
        super().load_shapes(shapes, replace=replace)

    def reset_state(self):
        self._explicit_selection = False
        super().reset_state()

"""This module defines labeling wrapper and related functions"""

from PyQt6.QtWidgets import QVBoxLayout, QWidget

from .label_widget import LabelingWidget


class LabelingWrapper(QWidget):
    """Wrapper widget for labeling module"""

    def __init__(
        self,
        parent,
        config=None,
        filename=None,
        output=None,
        output_file=None,
        output_dir=None,
    ):
        super().__init__()
        self.parent = parent

        # Create a labeling widget
        widget_class = LabelingWidget
        if config and config.get("xlabel_task") in {"obb", "seg"}:
            from anylabeling.xlabel_plus.widget import TaskLabelingWidget

            widget_class = TaskLabelingWidget
        self.view = widget_class(
            self,
            config=config,
            filename=filename,
            output=output,
            output_file=output_file,
            output_dir=output_dir,
        )

        # Create the main layout and put labeling into
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(self.view)
        self.setLayout(main_layout)

    def closeEvent(self, event):
        self.view.closeEvent(event)

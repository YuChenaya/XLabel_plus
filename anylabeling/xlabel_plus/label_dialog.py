"""Task label editor with completion and a fixed class vocabulary."""

import html

from PyQt6 import QtCore

from anylabeling.views.labeling.widgets.label_dialog import LabelDialog


class TaskLabelDialog(LabelDialog):
    @staticmethod
    def tr(source_text, disambiguation=None, n=-1):
        return QtCore.QCoreApplication.translate(
            "LabelDialog", source_text, disambiguation, n
        )

    def __init__(self, parent=None, **kwargs):
        self.label_policy = parent.label_policy
        kwargs["labels"] = list(self.label_policy.labels)
        super().__init__(parent=parent, **kwargs)
        self.edit.setToolTip("可输入或补全已有类别；新增类别需修改任务配置文件并重启。")

    def add_label_history(self, label, update_last_label=True):
        if self.label_policy.allows(label):
            super().add_label_history(label, update_last_label)

    def validate(self):
        label = self.edit.text().strip()
        if not self.label_policy.allows(label):
            self.parent().error_message(
                "类别未配置", html.escape(self.label_policy.error_message([label]))
            )
            return
        super().validate()

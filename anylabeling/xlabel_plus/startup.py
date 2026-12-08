from PyQt6 import QtWidgets


def choose_task():
    dialog = QtWidgets.QDialog()
    dialog.setWindowTitle("XLabel_plus · 选择标注任务")
    dialog.setMinimumWidth(480)
    layout = QtWidgets.QVBoxLayout(dialog)
    layout.setContentsMargins(28, 24, 28, 24)
    title = QtWidgets.QLabel("选择标注任务")
    title.setStyleSheet("font-size: 22px; font-weight: bold;")
    layout.addWidget(title)
    layout.addWidget(QtWidgets.QLabel("沿用 X-AnyLabeling 画布、快捷键及 AI 自动标注"))
    selection = []
    for task, caption in (
        ("obb", "OBB 旋转框检测\n图片：images　标注：同级 labels / XML\n右侧显示对象与 extra 属性"),
        ("seg", "SEG 多边形 / 点标注\n图片与 JSON 标注：images"),
    ):
        button = QtWidgets.QPushButton(caption)
        button.setMinimumHeight(100)

        def selected(_checked=False, task=task):
            selection.append(task)
            dialog.accept()

        button.clicked.connect(selected)
        layout.addWidget(button)
    if dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted:
        return selection[0]
    return None

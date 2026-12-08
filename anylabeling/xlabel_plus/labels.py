"""Fixed task class vocabulary, independent of UI history and model outputs."""

from .formats import MARKS


class TaskLabelPolicy:
    def __init__(self, task, labels, source="xlabel_plus_tasks.json"):
        self.task = task
        self.source = str(source)
        if not isinstance(labels, list) or not labels:
            raise ValueError(f"{self.source} 的 {task}.labels 必须是非空类别列表。")
        if any(not isinstance(label, str) or not label.strip()
               or label != label.strip() or label in MARKS for label in labels):
            raise ValueError(
                f"{self.source} 的 {task}.labels 必须包含非空类别名，"
                "不能含首尾空白或 AI 内部提示名称。"
            )
        if len(labels) != len(set(labels)):
            raise ValueError(f"{self.source} 的 {task}.labels 存在重复类别。")
        self.labels = tuple(labels)
        self.allowed = frozenset(labels)

    def allows(self, label):
        return isinstance(label, str) and label in self.allowed

    def unknown_labels(self, shapes):
        unknown = []
        for shape in shapes:
            label = shape.get("label")
            if isinstance(label, str) and label in MARKS:
                continue
            if not self.allows(label) and label not in unknown:
                unknown.append(label)
        return unknown

    def error_message(self, labels):
        names = ", ".join(repr(label) for label in labels)
        return (
            f"{self.task.upper()} 存在未配置类别：{names}。"
            f"请编辑 {self.source} 中的 {self.task}.labels 并重启，"
            "或将对象改为已有类别；原标注文件未覆盖。"
        )

    def validate_shapes(self, shapes):
        unknown = self.unknown_labels(shapes)
        if unknown:
            raise ValueError(self.error_message(unknown))

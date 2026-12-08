"""Bridge existing Shape / AutoLabelingResult objects to task codecs."""

import base64
import copy
from pathlib import Path

from PIL import Image

from anylabeling.views.labeling.label_file import LabelFile, LabelFileError
from anylabeling.views.labeling.shape import Shape
from .formats import DOCUMENT, label_path_for_image, read_document, write_document


class TaskLabelFile(LabelFile):
    task = None

    @classmethod
    def is_label_file(cls, filename):
        return Path(filename).suffix.lower() == cls.suffix

    def load(self, filename):
        try:
            data = read_document(filename, self.task)
            basename = Path(data["imagePath"].replace("\\", "/")).name
            image_dir = Path(self.image_dir) if self.image_dir else (
                Path(filename).parent.parent / "images" if self.task == "obb" else Path(filename).parent
            )
            image = image_dir / basename
            self.image_path = str(image.absolute())
            self.image_data = (base64.b64decode(data["imageData"]) if data.get("imageData")
                               else image.read_bytes())
            self.flags = data.get("flags", {})
            self.shapes = [Shape().load_from_dict(s) for s in data["shapes"]]
            standard = {"shapes", "flags", "version", "imagePath", "imageData", "imageWidth", "imageHeight"}
            self.other_data = {k: v for k, v in data.items() if k not in standard}
            self.other_data.setdefault("description", "")
            self.filename = str(filename)
        except Exception as exc:
            raise LabelFileError(str(exc)) from exc

    def save(self, filename=None, shapes=None, image_path=None, image_height=None,
             image_width=None, image_data=None, other_data=None, flags=None):
        try:
            data = copy.deepcopy(other_data or {})
            data.update(shapes=shapes or [], flags=flags or {}, imagePath=image_path,
                        imageWidth=image_width, imageHeight=image_height,
                        imageData=base64.b64encode(image_data).decode("ascii") if image_data else None)
            write_document(filename, self.task, data)
            self.filename = str(filename)
        except Exception as exc:
            raise LabelFileError(str(exc)) from exc


class ObbLabelFile(TaskLabelFile):
    task, suffix = "obb", ".xml"


class SegLabelFile(TaskLabelFile):
    task, suffix = "seg", ".json"


class TaskStorage:
    def __init__(self, task, label_policy=None):
        self.task = task
        self.label_policy = label_policy
        self.label_class = ObbLabelFile if task == "obb" else SegLabelFile

    def validate_shapes(self, shapes):
        if self.label_policy is not None:
            self.label_policy.validate_shapes(shapes)

    def path(self, image):
        return str(label_path_for_image(image, self.task))

    def read(self, path):
        return read_document(path, self.task)

    def load_existing_shapes(self, image):
        path = self.path(image)
        if not Path(path).exists():
            return None
        shapes = self.label_class(path).shapes
        self.validate_shapes([shape.to_dict() for shape in shapes])
        selected = []
        for shape in shapes:
            if shape.shape_type in {"rectangle", "rotation", "polygon"}:
                shape.selected = True
                selected.append(shape)
        return selected or None

    def save_result(self, image, result, store_data=False):
        # Failed/no-result predictions must never erase a valid annotation.
        if result is None:
            return
        path = self.path(image)
        if Path(path).exists():
            data = read_document(path, self.task)
        else:
            with Image.open(image) as im:
                width, height = im.size
            data = {"shapes": [], "flags": {}, "imagePath": Path(image).name,
                    "imageWidth": width, "imageHeight": height, "imageData": None}
        existing = data.get("shapes", [])
        incoming = [s.to_dict() for s in result.shapes]
        # Never overwrite unknown legacy classes, even in replacement mode.
        self.validate_shapes(existing)
        self.validate_shapes(incoming)
        if result.replace:
            # XML/Labelme JSON do not persist X-AnyLabeling's locked flag.
            data["shapes"] = incoming
        else:
            data["shapes"] = existing + incoming
        if result.description:
            data["description"] = result.description
        if getattr(result, "tags", None) is not None:
            data["tags"] = result.tags
        if getattr(result, "flags", None) is not None:
            data.setdefault("flags", {}).update(result.flags)
        if store_data and self.task == "seg":
            data["imageData"] = base64.b64encode(Path(image).read_bytes()).decode("ascii")
        write_document(path, self.task, data)

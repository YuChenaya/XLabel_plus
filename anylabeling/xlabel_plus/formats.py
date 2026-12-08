"""Portable, Qt-free annotation codecs and fixed dataset path policies."""

import copy
import json
import math
import os
from pathlib import Path
import tempfile
import xml.etree.ElementTree as ET


SOURCE = "_xlabel_source"
DOCUMENT = "_xlabel_document"
MARKS = {"AUTOLABEL_OBJECT", "AUTOLABEL_ADD", "AUTOLABEL_REMOVE"}
LABELME_KEYS = (
    "label", "points", "group_id", "description", "shape_type", "flags", "mask"
)


def extra_value(value):
    """Empty/missing attributes are absent; numeric zero is a real value."""
    if value is None or not str(value).strip():
        return None
    return str(value)


def clean_extra(attributes):
    value = extra_value(attributes.get("extra"))
    if value is None:
        attributes.pop("extra", None)
    else:
        attributes["extra"] = value


def label_path_for_image(image_path, task):
    image = Path(image_path).absolute()
    if image.parent.name.lower() != "images":
        raise ValueError("请选择采集批次的 images 文件夹，图片必须直接位于 images 下。")
    if task == "obb":
        return image.parent.parent / "labels" / (image.stem + ".xml")
    if task == "seg":
        return image.with_suffix(".json")
    raise ValueError(f"Unknown task: {task}")


def atomic_write(path, content):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    name = None
    try:
        fd, name = tempfile.mkstemp(prefix=".xlabel_", suffix=".tmp", dir=path.parent)
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        if name and os.path.exists(name):
            os.unlink(name)


def json_bytes(data):
    return (json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")


def rotation_points(cx, cy, width, height, angle):
    c, s = math.cos(angle), math.sin(angle)
    return [[cx + c*x - s*y, cy + s*x + c*y] for x, y in (
        (-width/2, -height/2), (width/2, -height/2),
        (width/2, height/2), (-width/2, height/2),
    )]


def normalize_shapes(shapes, task):
    """Only exact conversions. Never approximate a polygon by a fitted box."""
    result = []
    for original in shapes:
        if original.get("label") in MARKS:
            continue
        shape = copy.deepcopy(original)
        kind = shape.get("shape_type", "polygon")
        points = shape["points"]
        if kind == "rectangle" and len(points) == 2:
            (x1, y1), (x2, y2) = points
            points = [[min(x1,x2), min(y1,y2)], [max(x1,x2), min(y1,y2)],
                      [max(x1,x2), max(y1,y2)], [min(x1,x2), max(y1,y2)]]
        if kind == "rectangle":
            kind = "rotation" if task == "obb" else "polygon"
            shape["direction"] = 0.0
        elif task == "seg" and kind in {"rotation", "quadrilateral"}:
            kind = "polygon"
        allowed = {"rotation"} if task == "obb" else {"polygon", "point"}
        if kind not in allowed:
            raise ValueError(f"{task.upper()} 无法保存 {shape.get('label')!r} 的 {kind} 图形；"
                             "请使用对应任务的模型或先手工转换图形。原标注文件未覆盖。")
        expected = 4 if task == "obb" else (1 if kind == "point" else None)
        if (expected is not None and len(points) != expected) or (kind == "polygon" and len(points) < 3):
            raise ValueError(f"Invalid point count for {kind}: {len(points)}")
        if any(len(p) != 2 or not all(math.isfinite(float(v)) for v in p) for p in points):
            raise ValueError("标注坐标必须为有限的二维数值。")
        shape["points"] = [list(p) for p in points]
        shape["shape_type"] = kind
        if task == "obb":
            clean_extra(shape.setdefault("attributes", {}))
        result.append(shape)
    return result


def _read_xml(content):
    root = ET.fromstring(content)
    if root.tag != "annotation":
        raise ValueError("XML root must be annotation")
    shapes = []
    for obj in root.findall("object"):
        box = obj.find("robndbox")
        if box is None:
            raise ValueError("OBB XML object is missing robndbox")
        cx, cy, w, h, angle = [float(box.findtext(key)) for key in ("cx", "cy", "w", "h", "angle")]
        if w <= 0 or h <= 0 or not all(map(math.isfinite, (cx, cy, w, h, angle))):
            raise ValueError("Invalid robndbox geometry")
        points = rotation_points(cx, cy, w, h, angle)
        extra = extra_value(obj.findtext("extra"))
        shapes.append({
            "label": obj.findtext("name"), "points": points,
            "shape_type": "rotation", "direction": angle,
            "difficult": obj.findtext("difficult", "0") == "1",
            "flags": {}, "attributes": {} if extra is None else {"extra": extra},
            SOURCE: {"xml": ET.tostring(obj, encoding="unicode"), "points": points},
        })
    return {
        "shapes": shapes, "flags": {}, "imagePath": root.findtext("filename"),
        "imageData": None, "imageWidth": int(root.findtext("size/width")),
        "imageHeight": int(root.findtext("size/height")),
        DOCUMENT: {"xml": content.decode("utf-8-sig")},
    }


def _read_seg(content):
    source = json.loads(content.decode("utf-8-sig"))
    data = copy.deepcopy(source)
    data[DOCUMENT] = {"root": {k: v for k, v in source.items() if k != "shapes"}}
    for shape in data["shapes"]:
        shape[SOURCE] = {"json": copy.deepcopy(shape)}
    return data


def read_document(path, task):
    path = Path(path)
    content = path.read_bytes()
    try:
        data = _read_xml(content) if task == "obb" else _read_seg(content)
    except (ET.ParseError, TypeError, KeyError) as exc:
        raise ValueError(f"Invalid {task.upper()} annotation: {path.name}: {exc}") from exc
    if task == "obb":
        for shape in data["shapes"]:
            clean_extra(shape.setdefault("attributes", {}))
    return data


def _set_text(parent, key, value):
    node = parent.find(key)
    if node is None:
        node = ET.SubElement(parent, key)
    node.text = str(value)
    return node


def _encode_xml(data, label_path):
    source = data.get(DOCUMENT, {}).get("xml")
    root = ET.fromstring(source) if source else ET.Element("annotation")
    for obj in root.findall("object"):
        root.remove(obj)
    _set_text(root, "folder", "images")
    _set_text(root, "filename", Path(data["imagePath"]).name)
    image = Path(label_path).absolute().parent.parent / "images" / Path(data["imagePath"]).name
    _set_text(root, "path", str(image))
    src = root.find("source")
    if src is None:
        src = ET.SubElement(root, "source")
        _set_text(src, "database", "Unknown")
    size = root.find("size")
    if size is None:
        size = ET.SubElement(root, "size")
    _set_text(size, "width", data["imageWidth"])
    _set_text(size, "height", data["imageHeight"])
    if size.find("depth") is None:
        _set_text(size, "depth", 3)
    _set_text(root, "segmented", 0)
    for shape in data["shapes"]:
        source = shape.get(SOURCE, {})
        obj = ET.fromstring(source["xml"]) if "xml" in source else ET.Element("object")
        _set_text(obj, "name", shape["label"])
        for key, default in (("pose", "Unspecified"), ("truncated", "0")):
            if obj.find(key) is None:
                _set_text(obj, key, default)
        _set_text(obj, "difficult", int(bool(shape.get("difficult", False))))
        pts = shape["points"]
        # Keep the original angle (including > pi) for unedited geometry.
        if "xml" not in source or pts != source.get("points"):
            a, b, c, d = pts
            ux, uy = b[0]-a[0], b[1]-a[1]
            vx, vy = c[0]-b[0], c[1]-b[1]
            w, h = math.hypot(ux, uy), math.hypot(vx, vy)
            tolerance = 1e-5 * max(1, w, h)
            if (w <= 0 or h <= 0 or abs(ux*vx + uy*vy) > 1e-5*w*h
                    or math.hypot(a[0]+c[0]-b[0]-d[0], a[1]+c[1]-b[1]-d[1]) > tolerance):
                raise ValueError("旋转框四点不构成矩形，不能无损写入 robndbox。")
            box = obj.find("robndbox")
            if box is None:
                box = ET.SubElement(obj, "robndbox")
            for key, value in zip(("cx", "cy", "w", "h", "angle"),
                                  ((a[0]+c[0])/2, (a[1]+c[1])/2, w, h, math.atan2(uy, ux) % math.pi)):
                _set_text(box, key, value)
        # LabelImg2 uses round(..., 4) for pixels and round(..., 6) for radians.
        # Apply the same formatting even when re-saving an older fork's XML.
        box = obj.find("robndbox")
        for key in ("cx", "cy", "w", "h", "angle"):
            value = round(float(box.findtext(key)), 6 if key == "angle" else 4)
            if key in {"w", "h"} and value <= 0:
                raise ValueError("旋转框边长过小，按 LabelImg2 精度保存会变为零。")
            _set_text(box, key, value)
        attrs = shape.get("attributes", {})
        extra = obj.find("extra")
        value = extra_value(attrs.get("extra"))
        if value is not None:
            _set_text(obj, "extra", value)
        elif extra is not None:
            obj.remove(extra)
        root.append(obj)
    ET.indent(root, space="\t")
    return ET.tostring(root, encoding="utf-8", xml_declaration=False).replace(b" />", b"/>") + b"\n"


def _encode_seg(data):
    source = data.get(DOCUMENT, {}).get("root", {})
    # Unknown fields already present in an existing Labelme file are retained.
    result = copy.deepcopy(source) if source else {"version": "5.4.1"}
    result.update({k: data[k] for k in ("flags", "imageWidth", "imageHeight")})
    result["imagePath"] = Path(data["imagePath"]).name
    result["imageData"] = data.get("imageData")
    if source.get("imageData") and result["imageData"] is None:
        result["imageData"] = source["imageData"]
    result["shapes"] = []
    for shape in data["shapes"]:
        original = shape.get(SOURCE, {}).get("json")
        item = copy.deepcopy(original) if original is not None else dict.fromkeys(LABELME_KEYS)
        defaults = {"flags": {}, "description": "", "mask": None}
        for key in LABELME_KEYS:
            if key in item or key in {"label", "points", "shape_type", "flags"}:
                item[key] = copy.deepcopy(shape.get(key, defaults.get(key)))
        # Meaningful edits to fields absent in a legacy shape must not be lost.
        for key in ("group_id", "description"):
            if shape.get(key) not in (None, ""):
                item[key] = shape[key]
        result["shapes"].append(item)
    return json_bytes(result)


def write_document(path, task, document):
    data = copy.deepcopy(document)
    data["shapes"] = normalize_shapes(data["shapes"], task)
    content = _encode_xml(data, path) if task == "obb" else _encode_seg(data)
    atomic_write(path, content)
    return data

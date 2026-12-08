"""Read source annotations; round-trip only into a temporary directory.

python scripts/verify_task_data.py --data-root ../Data
"""

import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from anylabeling.xlabel_plus.formats import read_document, write_document


def xml_value(element):
    return (element.tag, element.attrib, (element.text or "").strip(),
            [xml_value(child) for child in element])


def expected_obb_object(obj):
    """Only intentional compatibility changes: omit empty extra; round values."""
    expected = ET.fromstring(ET.tostring(obj))
    extra = expected.find("extra")
    if extra is not None and not (extra.text or "").strip():
        expected.remove(extra)
    for key in ("cx", "cy", "w", "h", "angle"):
        node = expected.find(f"robndbox/{key}")
        node.text = str(round(float(node.text), 6 if key == "angle" else 4))
    return xml_value(expected)


def verify(data_root, through_shape=False):
    if through_shape:
        from anylabeling.views.labeling.shape import Shape

    totals = {}
    with tempfile.TemporaryDirectory(prefix="xlabel-corpus-") as directory:
        for folder, task, extension in (("det", "obb", "xml"), ("seg", "seg", "json")):
            count = shape_count = empty_count = 0
            for source in sorted((data_root / folder).rglob(f"*.{extension}")):
                before = source.read_bytes()
                data = read_document(source, task)
                if through_shape:
                    data["shapes"] = [Shape().load_from_dict(shape).to_dict() for shape in data["shapes"]]
                target = Path(directory) / task / source.relative_to(data_root / folder)
                write_document(target, task, data)
                if task == "seg":
                    assert json.loads(before) == json.loads(target.read_bytes()), source
                else:
                    old, new = ET.fromstring(before), ET.parse(target).getroot()
                    assert [expected_obb_object(o) for o in old.findall("object")] == [
                        xml_value(o) for o in new.findall("object")
                    ], source
                    for key in ("filename", "size/width", "size/height", "size/depth"):
                        assert old.findtext(key) == new.findtext(key), (source, key)
                    assert new.findtext("path") == str(target.parent.parent / "images" / data["imagePath"]), source
                    assert target.read_bytes().startswith(b"<annotation"), source
                assert hashlib.sha256(before).digest() == hashlib.sha256(source.read_bytes()).digest(), source
                count += 1
                shape_count += len(data["shapes"])
                empty_count += not data["shapes"]
            totals[task] = {"files": count, "shapes": shape_count, "empty_files": empty_count}
    print(json.dumps(totals, indent=2))
    if any(t["files"] == 0 for t in totals.values()):
        raise SystemExit("No annotations found for one task; check --data-root")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--through-shape", action="store_true",
                        help="Also round-trip through the original X-AnyLabeling Shape serialization")
    args = parser.parse_args()
    verify(args.data_root.resolve(), args.through_shape)

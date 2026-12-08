"""Run: python -m unittest discover -s tests -p test_xlabel_plus.py -v"""

import copy
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")
if os.name == "nt" and os.environ.get("WINDIR"):
    os.environ.setdefault("QT_QPA_FONTDIR", str(Path(os.environ["WINDIR"]) / "Fonts"))

from PIL import Image
from anylabeling.xlabel_plus.formats import (
    atomic_write, label_path_for_image, normalize_shapes,
    read_document, rotation_points, write_document,
)


def polygon(label="free"):
    return {"label": label, "shape_type": "polygon", "points": [[0.0, 0.0], [90.0, 0.0], [90.0, 70.0]],
            "group_id": None, "description": "", "flags": {}, "mask": None}


def document(shapes):
    return {"version": "5.4.1", "flags": {}, "shapes": shapes, "imagePath": "测试.jpg",
            "imageData": None, "imageHeight": 80, "imageWidth": 100}


def rotation(extra=None, angle=4.73):
    return {"label": "slot", "shape_type": "rotation", "direction": angle,
            "points": rotation_points(50, 40, 12, 25, angle),
            "attributes": {} if extra is None else {"extra": extra}}


class TestFormats(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="xlabel 测试 ")
        self.root = Path(self.temp.name)
        (self.root / "images").mkdir()
        self.image = self.root / "images" / "测试.jpg"
        Image.new("RGB", (100, 80)).save(self.image)

    def tearDown(self):
        self.temp.cleanup()

    def test_fixed_paths_and_independent_batches(self):
        self.assertEqual(label_path_for_image(self.image, "obb"), self.root / "labels/测试.xml")
        self.assertEqual(label_path_for_image(self.image, "seg"), self.image.with_suffix(".json"))
        with self.assertRaises(ValueError):
            label_path_for_image(self.root / "wrong/foo.jpg", "obb")
        second = self.root / "other/images/测试.jpg"
        self.assertNotEqual(label_path_for_image(second, "obb"), label_path_for_image(self.image, "obb"))

    def test_cli_rejects_class_override_for_fixed_tasks(self):
        for task in ("obb", "seg"):
            with self.subTest(task=task):
                result = subprocess.run(
                    [sys.executable, "-B", "-m", "anylabeling.app", "--task", task,
                     "--work-dir", str(self.root / ("config_" + task)),
                     "--qt-platform", "offscreen", "--no-auto-update-check",
                     "--labels", "invented"],
                    cwd=Path(__file__).resolve().parents[1], capture_output=True,
                    timeout=60,
                )
                self.assertEqual(result.returncode, 2, result.stderr.decode(errors="replace"))
                self.assertIn(b"--task-config", result.stderr)

    def test_label_policy_rejects_invalid_profiles_and_distinguishes_prompts(self):
        from anylabeling.xlabel_plus.labels import TaskLabelPolicy

        for labels in (None, [], "car", [""], [" car"], [1], ["car", "car"], ["AUTOLABEL_OBJECT"]):
            with self.subTest(labels=labels), self.assertRaises(ValueError):
                TaskLabelPolicy("obb", labels)
        policy = TaskLabelPolicy("obb", ["car", "slot"])
        self.assertTrue(policy.allows("car"))
        self.assertFalse(policy.allows("Car"))
        self.assertFalse(policy.allows("AUTOLABEL_OBJECT"))
        policy.validate_shapes([{"label": "car"}, {"label": "AUTOLABEL_OBJECT"}])
        with self.assertRaisesRegex(ValueError, "obb.labels"):
            policy.validate_shapes([{"label": "unknown"}])

    def test_obb_empty_extra_omitted_and_values_preserved(self):
        path = label_path_for_image(self.image, "obb")
        write_document(path, "obb", document([rotation(v) for v in (None, "", "0", "1")]))
        root = ET.parse(path).getroot()
        objects = root.findall("object")
        self.assertIsNone(objects[0].find("extra"))
        self.assertIsNone(objects[1].find("extra"))
        self.assertEqual(objects[2].findtext("extra"), "0")
        self.assertEqual(objects[3].findtext("extra"), "1")
        self.assertLess(float(objects[0].findtext("robndbox/angle")), math.pi)
        decoded = read_document(path, "obb")
        before = copy.deepcopy(decoded)
        write_document(path, "obb", decoded)
        after = read_document(path, "obb")
        self.assertEqual(before["shapes"], after["shapes"])
        self.assertFalse(self.image.with_suffix(".json").exists())

    def test_seg_schema_legacy_fields_and_point(self):
        point = {"label": "slot", "points": [[1.1, 2.2]], "shape_type": "point", "flags": {}}
        path = self.image.with_suffix(".json")
        initial = document([polygon(), point])
        atomic_write(path, json.dumps(initial).encode())
        loaded = read_document(path, "seg")
        loaded["checked"] = True
        loaded["shapes"][0]["score"] = 0.87
        write_document(path, "seg", loaded)
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), initial)
        reloaded = read_document(path, "seg")
        self.assertNotIn("checked", reloaded)
        self.assertNotIn("score", reloaded["shapes"][0])
        self.assertFalse((self.root / "labels").exists())
        self.assertFalse((self.root / ".xlabel_plus").exists())

    def test_embedded_image_and_external_edits(self):
        path = self.image.with_suffix(".json")
        initial = document([polygon()])
        initial["imageData"] = "dGVzdA=="
        initial["version"] = "5.2.1"
        atomic_write(path, json.dumps(initial).encode())
        loaded = read_document(path, "seg")
        loaded["checked"] = True
        loaded["imageData"] = None
        write_document(path, "seg", loaded)
        self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["imageData"], "dGVzdA==")
        initial["shapes"][0]["label"] = "edited outside"
        atomic_write(path, json.dumps(initial).encode())
        self.assertEqual(read_document(path, "seg")["shapes"][0]["label"], "edited outside")
        self.assertNotIn("checked", read_document(path, "seg"))

    def test_incompatible_shapes_and_atomic_failure_preserve_original(self):
        path = label_path_for_image(self.image, "obb")
        write_document(path, "obb", document([rotation()]))
        original = path.read_bytes()
        with self.assertRaises(ValueError):
            write_document(path, "obb", document([polygon()]))
        self.assertEqual(path.read_bytes(), original)
        with patch("anylabeling.xlabel_plus.formats.os.replace", side_effect=OSError("disk failure")):
            with self.assertRaises(OSError):
                atomic_write(path, b"partial")
        self.assertEqual(path.read_bytes(), original)
        self.assertFalse(list(path.parent.glob("*.tmp")))

    def test_empty_annotations_and_exact_rect_conversion(self):
        for task in ("obb", "seg"):
            path = label_path_for_image(self.image, task)
            write_document(path, task, document([]))
            self.assertEqual(read_document(path, task)["shapes"], [])
        self.assertFalse((self.root / ".xlabel_plus").exists())
        shape = {"label": "car", "shape_type": "rectangle", "points": [[80, 60], [10, 10]]}
        converted = normalize_shapes([shape], "obb")[0]
        self.assertEqual(converted["points"][0], [10, 10])
        self.assertEqual(shape["shape_type"], "rectangle")

    def test_changed_rotation_and_corrupt_xml(self):
        path = label_path_for_image(self.image, "obb")
        write_document(path, "obb", document([rotation("0")]))
        loaded = read_document(path, "obb")
        points = rotation_points(45.3, 32.1, 17.2, 28.8, 5.3)
        loaded["shapes"][0]["points"] = points
        write_document(path, "obb", loaded)
        decoded = read_document(path, "obb")
        # LabelImg2 uses angle % pi; corner order may shift by two vertices.
        for expected in points:
            self.assertLess(min(math.dist(expected, p) for p in decoded["shapes"][0]["points"]), 1e-4)
        atomic_write(path, b"<annotation>broken")
        with self.assertRaises(ValueError):
            read_document(path, "obb")

    def test_xml_matches_labelimg_style_path_and_decimal_precision(self):
        path = label_path_for_image(self.image, "obb")
        column = rotation("")
        column["label"] = "column"
        write_document(path, "obb", document([rotation("0"), column]))
        root = ET.parse(path).getroot()
        box = root.find("object/robndbox")
        box.find("cx").text = "625.204231707317"
        box.find("h").text = "65.4559000000001"
        box.find("angle").text = "6.103185"
        ET.SubElement(root.findall("object")[1], "extra")
        atomic_write(path, ET.tostring(root))
        loaded = read_document(path, "obb")
        self.assertEqual(loaded["shapes"][1]["attributes"], {})
        write_document(path, "obb", loaded)
        text = path.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("<annotation>\n\t<folder>images</folder>"))
        self.assertFalse(text.startswith("<?xml"))
        self.assertTrue(text.endswith("</annotation>\n"))
        root = ET.parse(path).getroot()
        self.assertEqual(root.findtext("path"), str(self.image.absolute()))
        self.assertEqual(root.findtext("object/robndbox/cx"), "625.2042")
        self.assertEqual(root.findtext("object/robndbox/h"), "65.4559")
        self.assertEqual(root.findtext("object/robndbox/angle"), "6.103185")
        self.assertEqual(root.findtext("object/extra"), "0")
        self.assertIsNone(root.findall("object")[1].find("extra"))

    def test_legacy_sidecar_is_never_read_or_written(self):
        path = label_path_for_image(self.image, "obb")
        write_document(path, "obb", document([rotation()]))
        state_file = self.root / ".xlabel_plus" / "obb" / (path.stem + ".json")
        state = {"document": document([rotation("1")]), "sha256": "legacy"}
        atomic_write(state_file, json.dumps(state).encode())
        self.assertEqual(read_document(path, "obb")["shapes"][0]["attributes"], {})
        before = state_file.read_bytes()
        for value in (None, "", "  ", 0):
            write_document(path, "obb", document([rotation(value)]))
            obj = ET.parse(path).getroot().find("object")
            if value == 0:
                self.assertEqual(obj.findtext("extra"), "0")
            else:
                self.assertIsNone(obj.find("extra"))
        self.assertEqual(state_file.read_bytes(), before)

    def test_failed_main_commit_preserves_annotation_without_sidecar(self):
        from anylabeling.xlabel_plus import formats
        path = label_path_for_image(self.image, "obb")
        write_document(path, "obb", document([rotation("0")]))
        original, real_replace = path.read_bytes(), formats.os.replace

        def fail_main(source, target):
            if Path(target) == path:
                raise OSError("main annotation is read-only")
            return real_replace(source, target)

        with patch.object(formats.os, "replace", side_effect=fail_main):
            with self.assertRaises(OSError):
                write_document(path, "obb", document([rotation("1")]))
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual(read_document(path, "obb")["shapes"][0]["attributes"]["extra"], "0")
        self.assertFalse((self.root / ".xlabel_plus").exists())

    def test_batch_ai_result_uses_only_task_format(self):
        from anylabeling.services.auto_labeling.types import AutoLabelingResult
        from anylabeling.views.labeling.shape import Shape
        from anylabeling.views.labeling.utils.batch import save_auto_labeling_result, load_existing_shapes
        from anylabeling.xlabel_plus.storage import TaskStorage
        from types import SimpleNamespace

        for task, shape in (("obb", rotation("1")), ("seg", polygon())):
            storage = TaskStorage(task)
            widget = SimpleNamespace(task_storage=storage, _config={"store_data": False})
            incoming = Shape().load_from_dict(shape)
            save_auto_labeling_result(widget, str(self.image), AutoLabelingResult([incoming]))
            path = Path(storage.path(self.image))
            self.assertTrue(path.exists())
            # Append is represented in the standard annotation itself.
            save_auto_labeling_result(
                widget, str(self.image), AutoLabelingResult([incoming], replace=False)
            )
            self.assertEqual(len(read_document(path, task)["shapes"]), 2)
            # Replace cannot retain runtime-only locked state without a sidecar.
            save_auto_labeling_result(widget, str(self.image), AutoLabelingResult([incoming]))
            self.assertEqual(len(read_document(path, task)["shapes"]), 1)
            before = path.read_bytes()
            save_auto_labeling_result(widget, str(self.image), None)
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(len(load_existing_shapes(str(self.image), storage)), 1)
            self.assertFalse((self.root / ".xlabel_plus").exists())

    def test_batch_class_whitelist_preserves_existing_and_new_files(self):
        from anylabeling.services.auto_labeling.types import AutoLabelingResult
        from anylabeling.views.labeling.shape import Shape
        from anylabeling.views.labeling.utils.batch import save_auto_labeling_result
        from anylabeling.xlabel_plus.labels import TaskLabelPolicy
        from anylabeling.xlabel_plus.storage import TaskStorage
        from types import SimpleNamespace

        for task, shape in (("obb", rotation()), ("seg", polygon())):
            with self.subTest(task=task):
                policy = TaskLabelPolicy(task, [shape["label"]])
                storage = TaskStorage(task, policy)
                widget = SimpleNamespace(task_storage=storage, _config={"store_data": False})
                valid = Shape().load_from_dict(shape)
                invalid = valid.copy()
                invalid.label = "unknown"
                path = Path(storage.path(self.image))
                write_document(path, task, document([shape]))
                original = path.read_bytes()
                for replace in (True, False):
                    with self.assertRaisesRegex(ValueError, "unknown"):
                        save_auto_labeling_result(
                            widget, str(self.image), AutoLabelingResult([valid, invalid], replace=replace)
                        )
                    self.assertEqual(path.read_bytes(), original)
                second = self.image.parent / ("new_" + task + ".jpg")
                Image.new("RGB", (100, 80)).save(second)
                with self.assertRaises(ValueError):
                    storage.save_result(str(second), AutoLabelingResult([invalid]))
                self.assertFalse(Path(storage.path(second)).exists())
                legacy = copy.deepcopy(shape)
                legacy["label"] = "old_unknown"
                write_document(path, task, document([legacy]))
                original = path.read_bytes()
                with self.assertRaisesRegex(ValueError, "old_unknown"):
                    storage.save_result(str(self.image), AutoLabelingResult([valid]))
                with self.assertRaises(ValueError):
                    storage.load_existing_shapes(str(self.image))
                storage.save_result(str(self.image), None)
                self.assertEqual(path.read_bytes(), original)
                self.assertFalse(list(path.parent.glob(".xlabel_*.tmp")))


class TestTaskUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PyQt6 import QtCore, QtWidgets
        QtCore.QCoreApplication.setAttribute(QtCore.Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="xlabel ui ")
        self.root = Path(self.temp.name)
        (self.root / "images").mkdir()
        self.image = self.root / "images/测试.jpg"
        Image.new("RGB", (100, 80)).save(self.image)
        from anylabeling.config import set_work_directory
        set_work_directory(str(self.root / "config"))
        from anylabeling import config as config_module
        config_module.current_config_file = str(self.root / "config/.xanylabelingrc")
        from anylabeling.resources import resources  # noqa: F401
        from PyQt6 import QtCore
        self.settings_patch = patch("PyQt6.QtCore.QSettings", side_effect=lambda *a, **k: self.settings(str(a[-1])))
        self.original_settings = QtCore.QSettings
        self.settings_patch.start()
        self.windows = []

    def settings(self, name):
        return self.original_settings(str(self.root / (name + ".ini")), self.original_settings.Format.IniFormat)

    def tearDown(self):
        for win in self.windows:
            win.labeling_widget.view.dirty = False
            win.close()
            win.deleteLater()
        self.app.processEvents()
        self.settings_patch.stop()
        self.temp.cleanup()

    def window(self, task, **options):
        from anylabeling.config import get_default_config
        from anylabeling.views.mainwindow import MainWindow
        cfg = get_default_config()
        cfg.update(xlabel_task=task, exif_scan_enabled=False, auto_save=True)
        cfg.update(options)
        win = MainWindow(self.app, config=cfg)
        self.windows.append(win)
        return win.labeling_widget.view

    def test_task_class_defaults_do_not_leak_across_launches(self):
        widget = self.window("seg", labels=["obb-only-class"])
        self.assertIn("free", widget._config["labels"])
        self.assertNotIn("obb-only-class", widget._config["labels"])
        with self.assertRaisesRegex(ValueError, "--task-config"):
            self.window("obb", xlabel_labels_override=["custom-class"])

    def assert_class_choices(self, widget, expected):
        from PyQt6.QtCore import Qt

        self.assertEqual(
            {widget.unique_label_list.item(i).data(Qt.ItemDataRole.UserRole)
             for i in range(widget.unique_label_list.count())}, set(expected)
        )
        self.assertEqual(
            {widget.label_dialog.label_list.item(i).text()
             for i in range(widget.label_dialog.label_list.count())}, set(expected)
        )

    def test_task_dialog_and_manual_edits_cannot_add_classes(self):
        from PyQt6.QtTest import QTest
        from PyQt6 import QtWidgets

        for task, shape in (("obb", rotation()), ("seg", polygon())):
            with self.subTest(task=task):
                path = label_path_for_image(self.image, task)
                write_document(path, task, document([shape]))
                original = path.read_bytes()
                widget = self.window(task)
                errors = []
                widget.error_message = lambda *args: errors.append(args)
                widget.load_file(str(self.image))
                configured = widget.profile["labels"]
                self.assert_class_choices(widget, configured)
                self.assertFalse(widget.label_dialog.edit.isReadOnly())
                widget.label_dialog.edit.clear()
                QTest.keyClicks(widget.label_dialog.edit, "invented")
                self.assertEqual(widget.label_dialog.edit.text(), "invented")
                widget.label_dialog.validate()
                self.assertEqual(widget.label_dialog.result(), QtWidgets.QDialog.DialogCode.Rejected)
                self.assertFalse(widget.actions.upload_label_classes_file.isEnabled())
                self.assertFalse(widget.actions.label_manager.isEnabled())
                widget._config["validate_label"] = None
                self.assertFalse(widget.validate_label("invented"))
                widget.canvas.set_editing(True)
                widget.canvas.select_shapes([widget.canvas.shapes[0]])
                with patch.object(widget.label_dialog, "pop_up", return_value=("invented", {}, None, "", False, [])):
                    widget.edit_label(widget.label_list[0])
                self.assertEqual(widget.canvas.shapes[0].label, shape["label"])
                self.assertEqual(path.read_bytes(), original)
                self.assert_class_choices(widget, configured)
                self.assertTrue(errors)
                widget.drawing_digit_shortcuts = {
                    1: {"mode": widget.default_shape, "label": "invented"},
                    2: {"mode": widget.default_shape, "label": shape["label"]},
                }
                with patch.object(widget, "toggle_draw_mode") as draw:
                    widget.create_digit_mode(1)
                    draw.assert_not_called()
                    self.assertIsNone(widget.digit_to_label)
                    widget.create_digit_mode(2)
                    draw.assert_called_once()
                    self.assertEqual(widget.digit_to_label, shape["label"])
                widget.label_dialog.edit.clear()
                QTest.keyClicks(widget.label_dialog.edit, shape["label"])
                self.assertEqual(widget.label_dialog.edit.text(), shape["label"])
                widget.label_dialog.validate()
                self.assertEqual(widget.label_dialog.result(), QtWidgets.QDialog.DialogCode.Accepted)

    def test_settings_rebuild_preserves_whitelist_and_native_behavior(self):
        from PyQt6 import QtWidgets
        from anylabeling.xlabel_plus.label_dialog import TaskLabelDialog
        from anylabeling.views.labeling.widgets.label_dialog import LabelDialog

        for task in ("obb", "seg", "native"):
            with self.subTest(task=task):
                widget = self.window(task)
                previous = widget.label_dialog
                completer = previous.edit.completer()
                self.assertEqual(completer.completionMode(), QtWidgets.QCompleter.CompletionMode.InlineCompletion)
                if task != "native":
                    completer.setCompletionPrefix("sl")
                    self.assertEqual(completer.currentCompletion(), "slot")
                widget._config["label_completion"] = "contains"
                widget._settings_runtime_applier.apply_label_dialog_runtime("label_completion")
                self.assertIsNot(widget.label_dialog, previous)
                if task == "native":
                    self.assertIs(type(widget.label_dialog), LabelDialog)
                    self.assertFalse(widget.label_dialog.edit.isReadOnly())
                    self.assertTrue(widget.validate_label("invented"))
                    self.assertTrue(widget.actions.upload_label_classes_file.isEnabled())
                else:
                    self.assertIs(type(widget.label_dialog), TaskLabelDialog)
                    self.assertFalse(widget.label_dialog.edit.isReadOnly())
                    self.assertFalse(widget.validate_label("invented"))
                    self.assert_class_choices(widget, widget.profile["labels"])
                    completer = widget.label_dialog.edit.completer()
                    self.assertEqual(completer.completionMode(), QtWidgets.QCompleter.CompletionMode.PopupCompletion)
                    completer.setCompletionPrefix("lot")
                    completions = completer.completionModel()
                    matched = {completions.index(i, 0).data() for i in range(completions.rowCount())}
                    self.assertEqual(matched, {label for label in widget.profile["labels"] if "lot" in label})

    def test_custom_file_is_only_class_source_and_reloads_on_restart(self):
        profile_path = self.root / "tasks.json"
        profiles = {"obb": {"labels": ["custom"]}, "seg": {"labels": ["free"]}}
        profile_path.write_text(json.dumps(profiles), encoding="utf-8")
        widget = self.window("obb", xlabel_task_config=str(profile_path), labels=["ignored"])
        self.assert_class_choices(widget, ["custom"])
        self.assertFalse(widget.validate_label("ignored"))
        profiles["obb"]["labels"].append("new_from_file")
        profile_path.write_text(json.dumps(profiles), encoding="utf-8")
        self.assertFalse(widget.validate_label("new_from_file"))
        restarted = self.window("obb", xlabel_task_config=str(profile_path))
        self.assert_class_choices(restarted, ["custom", "new_from_file"])
        self.assertTrue(restarted.validate_label("new_from_file"))

    def test_unknown_legacy_class_stays_visible_but_cannot_expand_choices_or_save(self):
        from anylabeling.services.auto_labeling.types import AutoLabelingResult
        from anylabeling.views.labeling.shape import Shape

        for task, shape in (("obb", rotation()), ("seg", polygon())):
            with self.subTest(task=task):
                legacy = copy.deepcopy(shape)
                legacy["label"] = "legacy_unknown"
                path = label_path_for_image(self.image, task)
                write_document(path, task, document([legacy]))
                original = path.read_bytes()
                widget = self.window(task)
                errors, notices = [], []
                widget.error_message = lambda *args: errors.append(args)
                widget.status = lambda *args: notices.append(args)
                self.assertTrue(widget.load_file(str(self.image)))
                self.assertFalse(widget.dirty)
                self.assertEqual(widget.canvas.shapes[0].label, "legacy_unknown")
                self.assertIn("legacy_unknown", widget.label_list[0].toolTip())
                self.assertIn("legacy_unknown", notices[-1][0])
                widget._get_rgb_by_label("another_unknown")
                self.assert_class_choices(widget, widget.profile["labels"])
                self.assertFalse(widget.save_labels(str(path)))
                self.assertTrue(widget.dirty)
                self.assertEqual(path.read_bytes(), original)
                widget.new_shapes_from_auto_labeling(AutoLabelingResult([Shape().load_from_dict(shape)]))
                self.assertEqual(widget.canvas.shapes[0].label, "legacy_unknown")
                self.assertEqual(path.read_bytes(), original)
                widget.canvas.set_editing(True)
                widget.canvas.select_shapes([widget.canvas.shapes[0]])
                with patch.object(widget.label_dialog, "pop_up", return_value=(shape["label"], {}, None, "", False, [])):
                    widget.edit_label(widget.label_list[0])
                self.assertFalse(widget.dirty)
                self.assertEqual(read_document(path, task)["shapes"][0]["label"], shape["label"])

    def test_single_image_ai_rejects_unknown_classes_and_keeps_prompt_shapes(self):
        from anylabeling.services.auto_labeling.types import AutoLabelingResult
        from anylabeling.views.labeling.shape import Shape

        for task, shape in (("obb", rotation()), ("seg", polygon())):
            with self.subTest(task=task):
                path = label_path_for_image(self.image, task)
                write_document(path, task, document([shape]))
                original = path.read_bytes()
                widget = self.window(task)
                errors = []
                widget.error_message = lambda *args: errors.append(args)
                widget.load_file(str(self.image))
                previous = widget.canvas.shapes[0]
                valid = Shape().load_from_dict(shape)
                invalid = valid.copy()
                invalid.label = "invented"
                for replace in (True, False):
                    widget.new_shapes_from_auto_labeling(AutoLabelingResult([valid, invalid], replace=replace))
                    self.assertEqual(widget.canvas.shapes, [previous])
                    self.assertFalse(widget.dirty)
                    self.assertEqual(path.read_bytes(), original)
                self.assertEqual(len(errors), 2)
                for mark in ("AUTOLABEL_OBJECT", "AUTOLABEL_ADD", "AUTOLABEL_REMOVE"):
                    self.assertTrue(widget.validate_label(mark))
                    prompt = Shape().load_from_dict({"label": mark, "shape_type": "point", "points": [[5, 5]]})
                    widget.new_shapes_from_auto_labeling(AutoLabelingResult([prompt], replace=False))
                    self.assertTrue(any(s.label == mark for s in widget.canvas.shapes))
                self.assertEqual(len(errors), 2)
                self.assertEqual(read_document(path, task)["shapes"][0]["label"], shape["label"])
                self.assertEqual(len(read_document(path, task)["shapes"]), 1)
                self.assert_class_choices(widget, widget.profile["labels"])

    def test_task_windows_use_upstream_chinese_translation_contexts(self):
        from PyQt6 import QtCore

        translator = QtCore.QTranslator()
        self.assertTrue(translator.load(":/languages/translations/zh_CN.qm"))
        self.app.installTranslator(translator)
        try:
            for task in ("obb", "seg", "native"):
                with self.subTest(task=task, language="zh_CN"):
                    widget = self.window(task, language="zh_CN")
                    self.assertEqual(widget.menus.file.title(), "\u6587\u4ef6")
                    self.assertEqual(widget.menus.edit.title(), "\u7f16\u8f91")
                    self.assertEqual(widget.tr("Save"), "\u4fdd\u5b58")
                    expected = QtCore.QCoreApplication.translate("Canvas", "Editing")
                    self.assertNotEqual(expected, "Editing")
                    self.assertEqual(widget.canvas.tr("Editing"), expected)
                    self.assertEqual(widget.canvas.loading_text,
                                     QtCore.QCoreApplication.translate("Canvas", "Loading..."))
                    self.assertEqual(widget.tr("Untranslated test text"), "Untranslated test text")
        finally:
            self.app.removeTranslator(translator)

        # A later English launch must not inherit a forced Chinese translation.
        for task in ("obb", "seg"):
            with self.subTest(task=task, language="en_US"):
                widget = self.window(task, language="en_US")
                self.assertEqual(widget.menus.file.title(), "File")
                self.assertEqual(widget.canvas.tr("Editing"), "Editing")

    def test_obb_gui_load_save_attribute_undo_and_ai_prompts(self):
        from PyQt6 import QtWidgets
        path = label_path_for_image(self.image, "obb")
        write_document(path, "obb", document([rotation("1")]))
        widget = self.window("obb")
        errors = []
        widget.error_message = lambda *args: errors.append(args)
        widget.import_image_folder(str(self.root / "images"), load=False)
        widget.load_file(str(self.image))
        self.assertFalse(errors)
        self.assertEqual(len(widget.canvas.shapes), 1)
        self.assertEqual(widget.canvas.shapes[0].attributes["extra"], "1")
        widget.update_attributes(0)
        combo = widget.grid_layout.itemAt(1).widget()
        self.assertIsInstance(combo, QtWidgets.QComboBox)
        combo.setCurrentIndex(combo.findData("0"))
        self.assertEqual(ET.parse(path).getroot().findtext("object/extra"), "0")
        self.assertIn("extra=0", widget.label_list[0].text())
        widget.undo_shape_edit()
        self.assertEqual(widget.canvas.shapes[0].attributes["extra"], "1")
        self.assertFalse(widget.actions.create_point_mode.isVisible())
        self.assertFalse(widget.actions.toggle_annotation_checked.isVisible())
        self.assertFalse(widget.actions.open_next_unchecked_image.isVisible())
        self.assertFalse(widget.actions.open_prev_unchecked_image.isVisible())
        for button in widget.tools.findChildren(QtWidgets.QToolButton):
            if button.defaultAction() is widget.actions.create_point_mode:
                self.assertTrue(button.isHidden())
        self.assertEqual(widget.actions.create_rotation_mode.shortcut().toString(), "O")
        widget.toggle_draw_mode(False, "point", disable_auto_labeling=False)
        self.assertEqual(widget.canvas.create_mode, "point")
        self.assertIsNotNone(widget.auto_labeling_widget.model_manager)
        self.assertFalse(self.image.with_suffix(".json").exists())

    def test_extra_selection_is_read_only_and_direct_xml_opens(self):
        path = label_path_for_image(self.image, "obb")
        write_document(path, "obb", document([rotation()]))
        original = path.read_bytes()
        widget = self.window("obb")
        widget.load_file(str(path))
        widget.update_attributes(0)
        self.assertEqual(path.read_bytes(), original)
        self.assertNotIn("extra", widget.canvas.shapes[0].attributes)
        self.assertFalse(widget.dirty)

    def test_blank_extra_hidden_but_configured_class_remains_editable(self):
        from anylabeling.views.labeling.shape import Shape
        column = rotation("")
        column["label"] = "column"
        path = label_path_for_image(self.image, "obb")
        write_document(path, "obb", document([rotation(), column]))
        # Simulate an existing LabelImg2 XML containing empty extra nodes.
        root = ET.parse(path).getroot()
        for obj in root.findall("object"):
            ET.SubElement(obj, "extra")
        atomic_write(path, ET.tostring(root))
        original = path.read_bytes()
        widget = self.window("obb")
        widget.load_file(str(self.image))
        for item in widget.label_list:
            self.assertNotIn("extra", item.text())
            self.assertNotIn("extra", item.shape().attributes)
        widget.update_attributes(1)
        self.assertTrue(widget.scroll_area.isHidden())
        self.assertTrue(widget.shape_attributes.isHidden())
        widget.update_attributes(0)
        self.assertFalse(widget.scroll_area.isHidden())
        combo = widget.grid_layout.itemAt(1).widget()
        self.assertEqual(combo.currentText(), "")
        self.assertEqual(path.read_bytes(), original)  # Loading/selecting never saves.
        combo.setCurrentIndex(combo.findData("0"))
        self.assertEqual(ET.parse(path).getroot().findtext("object/extra"), "0")
        combo.setCurrentIndex(0)
        self.assertNotIn("extra", widget.canvas.shapes[0].attributes)
        self.assertFalse(ET.parse(path).getroot().findall("object/extra"))
        new_shape = Shape().load_from_dict(rotation())
        widget.reset_attribute("car", new_shape)
        self.assertNotIn("extra", new_shape.attributes)
        new_shape.attributes["extra"] = "1"
        widget.reset_attribute("column", new_shape)
        self.assertNotIn("extra", new_shape.attributes)

    def test_obb_click_or_list_selection_survives_mouse_leaving(self):
        from PyQt6 import QtCore, QtGui
        from anylabeling.views.labeling.widgets.canvas import Canvas
        column = rotation()
        column.update(label="column", points=rotation_points(80, 55, 15, 15, 0))
        path = label_path_for_image(self.image, "obb")
        write_document(path, "obb", document([rotation("1"), column]))
        widget = self.window("obb")
        widget.load_file(str(self.image))
        canvas = widget.canvas
        canvas.set_editing(True)
        shape = canvas.shapes[0]

        def mouse(kind, point):
            button = QtCore.Qt.MouseButton.NoButton if kind == QtCore.QEvent.Type.MouseMove else QtCore.Qt.MouseButton.LeftButton
            buttons = button if kind == QtCore.QEvent.Type.MouseButtonPress else QtCore.Qt.MouseButton.NoButton
            position = (QtCore.QPointF(*point) + canvas.offset_to_center()) * canvas.scale
            event = QtGui.QMouseEvent(kind, position, position, button, buttons, QtCore.Qt.KeyboardModifier.NoModifier)
            QtCore.QCoreApplication.sendEvent(canvas, event)

        move = QtCore.QEvent.Type.MouseMove
        press, release = QtCore.QEvent.Type.MouseButtonPress, QtCore.QEvent.Type.MouseButtonRelease
        mouse(move, (50, 40))
        self.assertEqual(canvas.selected_shapes, [shape])
        mouse(move, (5, 75))
        self.assertEqual(canvas.selected_shapes, [])  # Hover preview still works.
        mouse(move, (50, 40))
        mouse(press, (50, 40))
        mouse(release, (50, 40))
        mouse(move, (5, 75))
        self.assertEqual(canvas.selected_shapes, [shape])
        self.assertFalse(widget.scroll_area.isHidden())
        mouse(move, (80, 55))  # Hovering another object must not replace selection.
        self.assertEqual(canvas.selected_shapes, [shape])
        self.assertEqual(widget.grid_layout.itemAt(1).widget().currentData(), "1")
        canvas.leaveEvent(None)
        self.assertFalse(widget.scroll_area.isHidden())
        mouse(move, (5, 75))
        mouse(press, (5, 75))
        mouse(release, (5, 75))
        self.assertEqual(canvas.selected_shapes, [])
        self.assertTrue(widget.scroll_area.isHidden())
        widget.label_list.select_item(widget.label_list[0])
        mouse(move, (5, 75))
        self.assertEqual(canvas.selected_shapes, [shape])
        # The OBB-only hover guard must not alter AI events or stored settings.
        canvas.is_auto_labeling = True
        with patch.object(Canvas, "mouseMoveEvent", side_effect=lambda event: self.assertTrue(canvas.h_shape_is_hovered)):
            mouse(move, (5, 75))
        self.assertTrue(canvas.h_shape_is_hovered)
        canvas.is_auto_labeling = False

    def test_task_chooser_buttons_and_cancel(self):
        from PyQt6 import QtCore, QtWidgets
        from anylabeling.xlabel_plus.startup import choose_task

        for task in ("obb", "seg", None):
            def choose(task=task):
                dialog = self.app.activeModalWidget()
                if task is None:
                    dialog.reject()
                else:
                    for button in dialog.findChildren(QtWidgets.QPushButton):
                        if button.text().startswith(task.upper()):
                            button.click()
                            break

            QtCore.QTimer.singleShot(0, choose)
            self.assertEqual(choose_task(), task)

    def test_seg_gui_ai_save_reload_and_mixed_points(self):
        from anylabeling.services.auto_labeling.types import AutoLabelingResult
        from anylabeling.views.labeling.shape import Shape
        point = {"label": "slot", "shape_type": "point", "points": [[5, 5]], "flags": {}}
        path = self.image.with_suffix(".json")
        write_document(path, "seg", document([polygon(), point]))
        widget = self.window("seg")
        errors = []
        widget.error_message = lambda *args: errors.append(args)
        widget.load_file(str(self.image))
        result = AutoLabelingResult([Shape().load_from_dict(polygon("car"))], replace=False)
        widget.new_shapes_from_auto_labeling(result)
        self.assertFalse(errors)
        self.assertEqual(len(json.loads(path.read_text(encoding="utf-8"))["shapes"]), 3)
        widget.load_file(str(self.image))
        self.assertEqual(widget.canvas.shapes[1].shape_type, "point")
        self.assertEqual(widget.actions.create_mode.shortcut().toString(), "P")
        self.assertFalse(widget.actions.create_rotation_mode.isVisible())
        self.assertFalse((self.root / "labels").exists())

    def review_images(self, task, annotations):
        directory = self.root / task / "images"
        directory.mkdir(parents=True)
        paths = []
        for index, shapes in enumerate(annotations, 1):
            path = directory / f"frame{index}.jpg"
            Image.new("RGB", (100, 80)).save(path)
            if shapes is not None:
                label = document(shapes)
                label["imagePath"] = path.name
                write_document(label_path_for_image(path, task), task, label)
            paths.append(path)
        return paths

    def test_slideshow_fixed_timing_pauses_and_resumes_after_manual_navigation(self):
        from PyQt6 import QtTest
        from PyQt6.QtCore import Qt

        paths = self.review_images("seg", [[polygon()], [], None, [polygon()]])
        original_labels = {path.with_suffix(".json"): path.with_suffix(".json").read_bytes()
                           for path in (paths[0], paths[1], paths[3])}
        widget = self.window("seg", keep_prev=True)
        widget.import_image_folder(str(paths[0].parent))
        widget.load_file(str(paths[-1]))
        window = self.windows[-1]
        window.show()
        window.activateWindow()
        self.app.processEvents()

        review = widget.slideshow
        self.assertTrue(review.isVisible())
        self.assertLess(
            review.mapTo(window, review.rect().bottomLeft()).y(),
            widget.central_widget().mapTo(window, widget.central_widget().rect().topLeft()).y(),
        )
        review.button.click()
        self.assertEqual(widget.filename, str(paths[0]))
        self.assertEqual(review.timer.interval(), 2000)
        self.assertIn("1 / 4 · 1 个实例 · 停留 2 秒", review.status.text())
        self.expire_review_timer(review)
        self.assertEqual(widget.filename, str(paths[1]))
        self.assertEqual(widget.canvas.shapes, [])
        self.assertEqual(review.timer.interval(), 2000)

        QtTest.QTest.keyClick(widget.canvas, Qt.Key.Key_D)
        self.assertEqual(widget.filename, str(paths[2]))
        self.assertEqual(review.button.text(), "继续轮播")
        self.assertFalse(review.timer.isActive())
        QtTest.QTest.keyClick(widget.canvas, Qt.Key.Key_A)
        self.assertEqual(widget.filename, str(paths[1]))
        review.seconds.setValue(1.25)
        review.button.click()
        self.assertEqual(widget.filename, str(paths[1]))
        self.assertTrue(review.timer.isActive())
        self.assertEqual(review.timer.interval(), 1250)

        self.expire_review_timer(review)
        self.assertEqual(widget.filename, str(paths[2]))
        self.assertIn("缺少标注", review.status.text())
        self.assertFalse(paths[2].with_suffix(".json").exists())
        self.expire_review_timer(review)
        self.assertEqual(widget.filename, str(paths[3]))
        self.assertTrue(review.timer.isActive())
        finished = QtTest.QSignalSpy(review.timer.timeout)
        review.timer.start(10)
        self.assertTrue(finished.wait(2000))
        self.assertEqual(widget.filename, str(paths[3]))
        self.assertEqual(review.button.text(), "从头播放")
        self.assertFalse(review.timer.isActive())
        self.assertEqual({path: path.read_bytes() for path in original_labels}, original_labels)
        review.button.click()
        self.assertEqual(widget.filename, str(paths[0]))

    @staticmethod
    def expire_review_timer(review):
        review.timer.stop()
        review.timer.timeout.emit()

    def test_slideshow_adaptive_timing_and_read_failure(self):
        for task, shapes, expected in (
            ("obb", [rotation()] * 12, 2000),
            ("seg", [polygon()], 1000),
        ):
            with self.subTest(task=task):
                paths = self.review_images(task, [shapes, None, []])
                bad = label_path_for_image(paths[2], task)
                bad.write_text("invalid annotation", encoding="utf-8")
                widget = self.window(task)
                widget.import_image_folder(str(paths[0].parent))
                review = widget.slideshow
                review.timing.setCurrentIndex(1)
                widget.dirty = True
                review.button.click()
                self.assertFalse(review.timer.isActive())
                self.assertIn("保存", review.status.text())
                widget.dirty = False
                review.button.click()
                self.assertEqual(review.timer.interval(), expected)
                self.expire_review_timer(review)
                self.assertIn("缺少标注", review.status.text())
                self.assertEqual(review.timer.interval(), 2000)
                self.expire_review_timer(review)
                self.assertFalse(review.timer.isActive())
                self.assertIn(paths[2].name, review.status.text())
                self.assertEqual(review.button.text(), "继续轮播")

    def test_slideshow_adaptive_bucket_boundaries(self):
        from anylabeling.xlabel_plus.slideshow import detection_dwell_ms, segmentation_dwell_ms

        self.assertEqual(
            [detection_dwell_ms(boxes) for boxes in (0, 1, 2, 4, 5, 9, 10, 15, 16)],
            [500, 500, 1000, 1000, 1500, 1500, 2000, 2000, 3000],
        )
        self.assertEqual(
            [segmentation_dwell_ms([], score) for score in (0, 1, 2, 4, 5, 8, 9, 14, 15)],
            [500, 500, 1000, 1000, 1500, 1500, 2000, 2000, 3000],
        )
        self.assertEqual(segmentation_dwell_ms([8], 0), 1000)
        self.assertEqual(segmentation_dwell_ms([100], 0), 2000)
        self.assertEqual(segmentation_dwell_ms([12], 5), 1500)
        self.assertEqual(segmentation_dwell_ms([13], 5), 2000)

    def test_seg_snap_key_preserves_save_and_moves_hide_shortcut(self):
        from PyQt6 import QtTest
        from PyQt6.QtCore import Qt
        from anylabeling.views.labeling.settings.controller import SettingsValidationError

        write_document(self.image.with_suffix(".json"), "seg", document([polygon()]))
        widget = self.window("seg")
        widget.load_file(str(self.image))
        window = self.windows[-1]
        window.show()
        window.activateWindow()
        widget.canvas.setFocus()
        self.app.processEvents()
        hide = widget.actions.hide_selected_polygons
        save = widget.actions.save
        save.setEnabled(True)
        hidden = QtTest.QSignalSpy(hide.triggered)
        saved = QtTest.QSignalSpy(save.triggered)
        controller = widget._settings_controller
        key = "shortcuts.hide_selected_polygons"
        self.assertEqual(controller.get_value(key), "J")
        self.assertEqual(hide.shortcut().toString(), "J")
        self.assertEqual(widget._config["shortcuts"]["hide_selected_polygons"], "S")
        with self.assertRaises(SettingsValidationError):
            controller.update_field("shortcuts.open_next", "S")
        with self.assertRaises(SettingsValidationError):
            controller.update_field("shortcuts.open_next", "J")

        widget.canvas.select_shapes(widget.canvas.shapes)
        QtTest.QTest.keyPress(widget.canvas, Qt.Key.Key_S)
        self.assertTrue(widget.canvas._snap_key_held)
        self.assertEqual(len(hidden), 0)
        QtTest.QTest.keyRelease(widget.canvas, Qt.Key.Key_S)
        QtTest.QTest.keyClick(widget.canvas, Qt.Key.Key_S, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(len(saved), 1)
        QtTest.QTest.keyClick(widget.canvas, Qt.Key.Key_J)
        self.assertEqual(len(hidden), 1)
        self.assertFalse(widget.canvas.shapes[0].visible)
        for task in ("obb", "native"):
            self.assertEqual(self.window(task).actions.hide_selected_polygons.shortcut().toString(), "S")

    def test_seg_snap_keeps_exact_coordinates_in_create_and_edit(self):
        from PyQt6 import QtCore, QtGui, QtTest, QtWidgets
        from PyQt6.QtCore import QPointF, Qt
        from anylabeling.xlabel_plus.canvas import SegCanvas
        from anylabeling.views.labeling.shape import Shape

        canvas = SegCanvas(parent=None)
        self.addCleanup(canvas.close)
        pixmap = QtGui.QPixmap(120, 100)
        pixmap.fill(QtGui.QColor("black"))
        canvas.load_pixmap(pixmap)
        canvas.resize(350, 300)
        canvas.show()
        self.app.processEvents()
        target = QPointF(43.123456789, 41.234567891)
        source = Shape(label="free", shape_type="polygon")
        source.points = [target, QPointF(5, 5), QPointF(10, 85)]
        source.close()
        hidden = Shape(label="slot", shape_type="point")
        hidden.points = [target + QPointF(4, 0)]
        hidden.close()
        canvas.load_shapes([source, hidden])
        canvas.set_shape_visible(hidden, False)

        def mouse(
            kind, pos, button=Qt.MouseButton.NoButton,
            buttons=Qt.MouseButton.NoButton, modifiers=Qt.KeyboardModifier.NoModifier,
        ):
            local = (pos + canvas.offset_to_center()) * canvas.scale
            event = QtGui.QMouseEvent(kind, local, local, button, buttons, modifiers)
            QtWidgets.QApplication.sendEvent(canvas, event)

        move = QtCore.QEvent.Type.MouseMove
        press = QtCore.QEvent.Type.MouseButtonPress
        release = QtCore.QEvent.Type.MouseButtonRelease
        left = Qt.MouseButton.LeftButton
        for scale in (0.5, 2.0):
            with self.subTest(scale=scale):
                canvas.scale = scale
                canvas.set_editing(False)
                canvas.create_mode = "polygon"
                QtTest.QTest.keyPress(canvas, Qt.Key.Key_S)
                mouse(move, target + QPointF(21 / scale, 0))
                self.assertIsNone(canvas._snap_target)
                mouse(move, target + QPointF(19 / scale, 0))
                self.assertEqual(canvas._snap_target, target)
                center = ((target + canvas.offset_to_center()) * scale).toPoint()
                self.assertEqual(canvas.grab().toImage().pixelColor(center).name(), "#ff00ff")
                mouse(press, target + QPointF(4, 0), left, left)
                self.assertEqual(canvas.current[0], target)
                mouse(press, QPointF(100, 25), left, left)
                mouse(press, QPointF(10, 85) + QPointF(4, 0), left, left)
                self.assertEqual(canvas.current[-1], source[-1])
                QtTest.QTest.keyRelease(canvas, Qt.Key.Key_S)
                self.assertIsNone(canvas._snap_target)
                QtTest.QTest.keyClick(canvas, Qt.Key.Key_Escape)

        canvas.create_mode = "point"
        QtTest.QTest.keyPress(canvas, Qt.Key.Key_S)
        mouse(press, target + QPointF(4, 0), left, left)
        self.assertEqual(canvas.shapes[-1][0], target)
        QtTest.QTest.keyRelease(canvas, Qt.Key.Key_S)
        canvas.load_shapes([source, hidden])
        canvas.set_editing(True)
        source_point = source[1]
        mouse(move, source_point)
        QtTest.QTest.keyPress(canvas, Qt.Key.Key_S)
        mouse(press, source_point, left, left)
        self.assertEqual(source[1], source_point)
        mouse(move, target + QPointF(2, 0), buttons=left,
              modifiers=Qt.KeyboardModifier.ShiftModifier)
        self.assertIsNone(canvas._snap_target)
        mouse(move, target + QPointF(2, 0), buttons=left)
        self.assertEqual((source[1].x(), source[1].y()), (target.x(), target.y()))
        mouse(release, target, left)
        self.assertIsNone(canvas._snap_target)
        canvas.focusOutEvent(QtGui.QFocusEvent(QtCore.QEvent.Type.FocusOut))
        self.assertFalse(canvas._snap_key_held)

    def test_seg_class_labels_follow_real_geometry_and_stay_in_view(self):
        from PyQt6 import QtGui
        from anylabeling.xlabel_plus.canvas import SegCanvas
        from anylabeling.views.labeling.shape import Shape

        widget = self.window("seg")
        canvas = widget.canvas
        self.assertIsInstance(canvas, SegCanvas)
        canvas.resize(320, 200)
        font = QtGui.QFont("Arial", canvas.label_font_size)
        metrics = QtGui.QFontMetrics(font)
        width = metrics.tightBoundingRect("free").width() + 8
        height = metrics.height() + 4

        triangle = Shape().load_from_dict({
            "label": "free",
            "shape_type": "polygon",
            "points": [[10, 100], [80, 45], [150, 100]],
        })
        transform = QtGui.QTransform()
        transform.scale(2, 2)
        rect, text_pos = canvas._custom_label_layout(
            triangle, transform, width, height, metrics, 4, 2
        )
        anchor = transform.map(triangle.points[1])
        # The old bounding-box anchor would have x=20. The label now follows
        # the actual top vertex at x=160 and keeps a fixed screen-space gap.
        self.assertEqual(rect.left(), int(anchor.x()) + canvas.label_gap)
        self.assertLess(rect.bottom(), int(anchor.y()))
        self.assertTrue(rect.contains(text_pos.x(), text_pos.y()))

        edge_point = Shape().load_from_dict({
            "label": "slot",
            "shape_type": "point",
            "points": [[318, 2]],
        })
        rect, _ = canvas._custom_label_layout(
            edge_point, QtGui.QTransform(), width, height, metrics, 4, 2
        )
        self.assertGreaterEqual(rect.left(), 0)
        self.assertGreaterEqual(rect.top(), 0)
        self.assertLessEqual(rect.right(), canvas.width() - 1)
        self.assertLessEqual(rect.bottom(), canvas.height() - 1)
        self.assertLess(rect.right(), 318)  # Flipped left of the point.
        self.assertGreater(rect.top(), 2)  # Flipped below the top edge.

    def test_obb_labels_stay_outside_rotated_boxes_during_zoom_and_pan(self):
        from PyQt6 import QtCore, QtGui
        from anylabeling.views.labeling.shape import Shape

        canvas = self.window("obb").canvas
        canvas.resize(1000, 800)
        metrics = QtGui.QFontMetrics(QtGui.QFont("Arial", canvas.label_font_size))
        width, height = 90, metrics.height() + 4
        for angle in (0, 0.35, math.pi / 4, math.pi / 2, 3.9, 6.0):
            shape = Shape().load_from_dict({
                "label": "car", "shape_type": "rotation",
                "points": rotation_points(300, 220, 180, 80, angle),
            })
            original = [QtCore.QPointF(p) for p in shape.points]
            for scale in (0.5, 1, 2):
                with self.subTest(angle=angle, scale=scale):
                    transform = QtGui.QTransform(scale, 0, 0, scale, 80, 80)
                    rect, _ = canvas._custom_label_layout(
                        shape, transform, width, height, metrics, 4, 2
                    )
                    outline = QtGui.QPainterPath()
                    outline.addPolygon(QtGui.QPolygonF([transform.map(p) for p in shape.points]))
                    outline.closeSubpath()
                    self.assertFalse(outline.intersects(QtCore.QRectF(rect)))
                    if angle == 0:
                        self.assertEqual(rect.left(), round(transform.map(shape.points[0]).x()))
                        self.assertLess(rect.bottom(), transform.map(shape.points[0]).y())
                    # Moving the view must move the label by the same amount.
                    panned = QtGui.QTransform(scale, 0, 0, scale, 97, 91)
                    moved, _ = canvas._custom_label_layout(
                        shape, panned, width, height, metrics, 4, 2
                    )
                    self.assertEqual(moved, rect.translated(17, 11))
                    # XML may encode equivalent corners in another order.
                    shape.points = shape.points[1:] + shape.points[:1]
                    reordered, _ = canvas._custom_label_layout(
                        shape, transform, width, height, metrics, 4, 2
                    )
                    self.assertEqual(reordered, rect)
                    shape.points = [QtCore.QPointF(p) for p in original]
            self.assertEqual(shape.points, original)

    def test_obb_labels_use_scrolled_viewport_without_edge_pinning(self):
        from PyQt6 import QtCore, QtGui
        from anylabeling.views.labeling.shape import Shape

        canvas = self.window("obb").canvas
        canvas.resize(1000, 800)
        metrics = QtGui.QFontMetrics(QtGui.QFont("Arial", canvas.label_font_size))
        visible = QtCore.QRect(100, 80, 500, 400)
        shape = Shape().load_from_dict({
            "label": "car", "shape_type": "rotation",
            "points": rotation_points(230, 150, 180, 120, 0),
        })
        with patch.object(canvas, "visibleRegion", return_value=QtGui.QRegion(visible)):
            rect, _ = canvas._custom_label_layout(
                shape, QtGui.QTransform(), 90, metrics.height() + 4, metrics, 4, 2
            )
            self.assertTrue(visible.contains(rect))
            self.assertFalse(shape.bounding_rect().intersects(QtCore.QRectF(rect)))
            # Once the anchor leaves the viewport, the label follows it; it
            # must not stay stuck at the viewport edge over another object.
            panned = QtGui.QTransform(1, 0, 0, 1, -120, 0)
            rect, _ = canvas._custom_label_layout(
                shape, panned, 90, metrics.height() + 4, metrics, 4, 2
            )
            self.assertEqual(rect.left(), 20)
            self.assertLess(rect.left(), visible.left())

    def test_save_failure_keeps_dirty(self):
        from anylabeling.views.labeling.shape import Shape
        widget = self.window("obb")
        widget.load_file(str(self.image))
        errors = []
        widget.error_message = lambda *args: errors.append(args)
        widget.load_shapes([Shape().load_from_dict(polygon())])
        widget.set_dirty()
        self.assertTrue(widget.dirty)
        self.assertTrue(errors)
        self.assertFalse(Path(widget.get_label_file()).exists())


if __name__ == "__main__":
    unittest.main()

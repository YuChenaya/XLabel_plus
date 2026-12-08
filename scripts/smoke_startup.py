"""Exercise the real CLI startup offscreen with an isolated demo dataset."""

import argparse
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--task", choices=("obb", "seg"), required=True)
    parser.add_argument("--screenshot", type=Path)
    parser.add_argument("--installed", action="store_true")
    parser.add_argument("--language", choices=("en_US", "zh_CN"), default="en_US")
    args = parser.parse_args()
    if not args.installed:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    if os.name == "nt" and os.environ.get("WINDIR"):
        os.environ.setdefault("QT_QPA_FONTDIR", str(Path(os.environ["WINDIR"]) / "Fonts"))
    from PyQt6 import QtCore
    from PIL import Image
    from anylabeling import app as app_module
    from anylabeling.views import mainwindow
    from anylabeling.xlabel_plus.formats import label_path_for_image, write_document, rotation_points

    with tempfile.TemporaryDirectory(prefix="xlabel startup ") as directory:
        root = Path(directory)
        images = root / "images"
        images.mkdir()
        image = images / "demo.jpg"
        Image.new("RGB", (640, 480), (45, 55, 70)).save(image)
        shapes = ([{"label": "slot", "shape_type": "rotation", "attributes": {"extra": "1"},
                    "points": rotation_points(320, 240, 170, 90, 0.3), "direction": 0.3}]
                  if args.task == "obb" else [
                      {"label": "free", "shape_type": "polygon", "points": [[90, 90], [520, 120], [460, 360], [120, 400]], "flags": {}},
                      {"label": "slot", "shape_type": "point", "points": [[300, 280]], "flags": {}},
                  ])
        write_document(label_path_for_image(image, args.task), args.task,
                       {"shapes": shapes, "imagePath": image.name, "imageData": None,
                        "imageWidth": 640, "imageHeight": 480, "flags": {}})
        real_window, real_settings = mainwindow.MainWindow, QtCore.QSettings
        failures = []

        def window_factory(*a, **kw):
            win = real_window(*a, **kw)

            def verify():
                try:
                    widget = win.labeling_widget.view
                    assert widget.task == args.task
                    expected_file = "文件" if args.language == "zh_CN" else "File"
                    assert widget.menus.file.title() == expected_file
                    expected_editing = QtCore.QCoreApplication.translate("Canvas", "Editing")
                    if args.language == "zh_CN":
                        assert expected_editing != "Editing"
                    assert widget.canvas.tr("Editing") == expected_editing
                    assert len(widget.canvas.shapes) == len(shapes)
                    assert widget.auto_labeling_widget.model_manager is not None
                    assert widget.save_labels(widget.get_label_file())
                    assert not (root / ".xlabel_plus").exists()
                    if args.task == "obb":
                        widget.update_attributes(0)
                    if args.screenshot:
                        args.screenshot.parent.mkdir(parents=True, exist_ok=True)
                        assert win.grab().save(str(args.screenshot))
                    print(json.dumps({"task": args.task, "language": args.language,
                                      "loaded_shapes": len(shapes), "startup": "ok",
                                      "module": app_module.__file__}))
                except Exception as exc:
                    failures.append(repr(exc))
                finally:
                    win.labeling_widget.view.dirty = False
                    win.close()
                    win.app.quit()

            QtCore.QTimer.singleShot(750, verify)
            return win

        sys.argv = ["xlabel-plus", "--task", args.task, "--filename", str(images),
                    "--work-dir", str(root / "config"), "--no-auto-update-check",
                    "--config", json.dumps({"language": args.language})]
        with patch.object(mainwindow, "MainWindow", window_factory), patch.object(
            QtCore, "QSettings", side_effect=lambda *a, **kw: real_settings(str(root / "settings.ini"), real_settings.Format.IniFormat)
        ):
            try:
                app_module.main()
            except SystemExit as exc:
                if exc.code not in (0, None):
                    raise
        if failures:
            raise RuntimeError(failures)


if __name__ == "__main__":
    main()

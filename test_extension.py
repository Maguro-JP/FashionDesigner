"""AtelIer 拡張の試験。拡張の形、ダイアログでメッシュが作れること、本体の置き場読み込みで登録できること"""
import json
import os
import shutil
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "atelier_extension"))

try:
    from PySide6.QtWidgets import QApplication, QMainWindow
    HAS_QT = True
except ImportError:
    HAS_QT = False


def _app():
    return QApplication.instance() or QApplication([])


@unittest.skipUnless(HAS_QT, "PySide6 が無い環境では拡張の試験をしない")
class ExtensionShapeTest(unittest.TestCase):
    def test_manifest_and_object(self):
        spec = json.loads((ROOT / "atelier_extension" / "extension.json").read_text(encoding="utf-8"))
        self.assertEqual(spec["module"], "fashion_designer.extension")
        self.assertEqual(spec["attr"], "EXTENSION")
        from fashion_designer.extension import EXTENSION
        self.assertEqual(EXTENSION.name, "fashion-designer")
        self.assertTrue(callable(EXTENSION.attach))

    def test_attach_adds_menu(self):
        _app()
        from fashion_designer.extension import EXTENSION
        win = QMainWindow()
        EXTENSION.attach(win)
        titles = [a.text() for a in win.menuBar().actions()]
        self.assertIn("ファッションデザイン", titles)


@unittest.skipUnless(HAS_QT, "PySide6 が無い環境では拡張の試験をしない")
class DialogTest(unittest.TestCase):
    def setUp(self):
        _app()
        from fashion_designer.extension import MeshDialog
        self.dlg = MeshDialog()

    def test_default_obj_builds(self):
        obj = self.dlg.current_obj()
        self.assertIn("# FashionDesigner mesh export", obj)
        self.assertTrue(any(line.startswith("v ") for line in obj.splitlines()))
        self.assertTrue(any(line.startswith("f ") for line in obj.splitlines()))
        glb = self.dlg.current_glb()
        self.assertEqual(glb[:4], b"glTF")

    def test_self_intersecting_outline_is_an_error(self):
        # 蝶ネクタイ型（自己交差）の輪郭は core が拒否する
        self.dlg._custom_points = [(0, 0), (100, 100), (100, 0), (0, 100)]
        with self.assertRaises(ValueError):
            self.dlg.current_obj()
        self.dlg._refresh()
        self.assertNotEqual(self.dlg.status.text(), "")
        self.assertTrue(self.dlg.preview.pixmap().isNull())


class DropInLoadTest(unittest.TestCase):
    """本体（AtelIer）の load_dropins で、インストールした形のフォルダが登録できること"""

    def test_loads_through_atelier(self):
        atelier_home = os.environ.get("ATELIER_HOME", str(ROOT.parent / "AtelIer-work"))
        if not (Path(atelier_home) / "atelier" / "extensions.py").is_file():
            self.skipTest("AtelIer のソースが近くに無い")
        sys.path.insert(0, atelier_home)
        from atelier import extensions
        with TemporaryDirectory() as d:
            dst = Path(d) / "FashionDesigner"
            shutil.copytree(ROOT / "atelier_extension", dst)
            shutil.copy2(ROOT / "mesh_core.py", dst / "mesh_core.py")
            
            names = extensions.load_dropins(Path(d))
            self.assertIn("fashion-designer", names)
            self.assertIn("fashion-designer", [e.name for e in extensions.registered()])


@unittest.skipUnless(HAS_QT, "PySide6 が無い環境では拡張の試験をしない")
class FlatOnCanvasTest(unittest.TestCase):
    def press(self, widget):
        from PySide6.QtWidgets import QPushButton
        next(b for b in widget.findChildren(QPushButton) if b.text() == "キャンバスに置く").click()

    def test_the_menu_opens_it_and_the_drawing_goes_to_the_canvas(self):
        """メニューから開いた窓の平面図が、置く口（place_svg）のある AtelIer へそのまま届いて閉じる。口の無い前の版では、押せない物を出さない"""
        _app()
        from fashion_designer.extension import EXTENSION
        from fashion_designer.flat_dialog import FlatDialog

        class Window(QMainWindow):
            got = []

            def place_svg(self, svg, name):
                self.got.append((svg, name))
                return True
        win = Window()
        EXTENSION.attach(win)
        menu = next(a.menu() for a in win.menuBar().actions() if a.text() == "ファッションデザイン")
        opened = []
        real, FlatDialog.exec = FlatDialog.exec, lambda dlg: opened.append(dlg) or 0
        try:
            next(a for a in menu.actions() if a.text() == "平面図を作る…").trigger()
        finally:
            FlatDialog.exec = real
        self.press(opened[0])
        self.assertEqual([svg for svg, _ in win.got], [opened[0].current_svg()])
        self.assertTrue(win.got[0][0].startswith("<svg"))
        self.assertEqual(opened[0].result(), FlatDialog.Accepted)
        old = QMainWindow()
        with self.assertRaises(StopIteration):
            self.press(FlatDialog(old))

    def test_a_saved_spec_draws_its_own_garment(self):
        """サイトで作った仕様（GarmentSpec の JSON）を開くと、その服の平面図になる"""
        _app()
        from fashion_designer import flat_core
        from fashion_designer.flat_dialog import FlatDialog
        text = (ROOT / "samples" / "canva-painter" / "spec.json").read_text(encoding="utf-8")
        dlg = FlatDialog()
        dlg.load(text)
        self.assertEqual(dlg.current_svg(), flat_core.build_svg(flat_core.garments(text)[0], "front"))


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(HAS_QT, "PySide6 が無い環境では拡張の試験をしない")
class PresetPointsTest(unittest.TestCase):
    def test_unknown_shape_is_an_error_not_a_rectangle(self):
        from fashion_designer.extension import preset_points
        with self.assertRaises(ValueError):
            preset_points("hexagon", 100, 100)

    def test_circle_stays_a_circle_when_width_and_height_differ(self):
        from fashion_designer.extension import preset_points
        pts = preset_points("circle", 200, 100)
        xs = [x for x, _ in pts]
        ys = [y for _, y in pts]
        self.assertAlmostEqual(max(xs) - min(xs), max(ys) - min(ys), places=6)

    def test_load_core_returns_module_with_mesh_api(self):
        from fashion_designer.extension import load_core
        core = load_core()
        for name in ("extruded_mesh", "export_obj", "export_glb"):
            self.assertTrue(callable(getattr(core, name, None)), name)

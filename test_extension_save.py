"""AtelIer 拡張ダイアログの保存失敗が、未処理例外でなく警告通知になることの試験。

_save_obj / _save_glb の書込みが try の外にあり、保存先が書けないと
OSError がそのまま漏れていた。他の Designer 拡張と同じく、失敗は
QMessageBox の警告に変える。

PySide6 が無い環境では最小の Qt スタブを入れて同じ振る舞いを確かめる
（ダイアログの生成と保存経路だけが対象で、描画の中身は見ない）。
"""
import os
import sys
import types
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "atelier_extension"))

try:
    import PySide6  # noqa: F401
    HAS_QT = True
except ImportError:
    HAS_QT = False


class _Dummy:
    def __init__(self, *args, **kwargs):
        pass

    def __call__(self, *args, **kwargs):
        return _Dummy()

    def __getattr__(self, name):
        return _Dummy()


class _DummyMeta(type):
    def __getattr__(cls, name):
        return _Dummy()


def _dummy_class(name):
    return _DummyMeta(name, (_Dummy,), {})


class _SpinBox(_Dummy):
    def setRange(self, lo, hi):
        pass

    def setValue(self, value):
        self._value = value

    def value(self):
        return getattr(self, "_value", 0)


class _ComboBox(_Dummy):
    def addItem(self, label, data=None):
        self._data = data

    def currentData(self):
        return getattr(self, "_data", "rect")


def _install_qt_stubs():
    modules = {}
    for name in ("PySide6.QtCore", "PySide6.QtGui", "PySide6.QtWidgets"):
        mod = types.ModuleType(name)
        mod.__getattr__ = lambda attr: _dummy_class(attr)
        modules[name] = mod
    modules["PySide6.QtWidgets"].QSpinBox = _SpinBox
    modules["PySide6.QtWidgets"].QComboBox = _ComboBox
    package = types.ModuleType("PySide6")
    package.__path__ = []
    sys.modules["PySide6"] = package
    sys.modules.update(modules)


def _app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


class SaveFailureTest(unittest.TestCase):
    def setUp(self):
        # スタブはこの試験の中だけに閉じ込める（他の試験の import 環境を変えない）
        self._stubbed = not HAS_QT
        if HAS_QT:
            _app()
        else:
            _install_qt_stubs()
        from fashion_designer import extension
        self.ext = extension
        self.dlg = extension.MeshDialog()
        self.warnings = []
        warnings = self.warnings

        class FakeMessageBox:
            @staticmethod
            def warning(parent, title, text):
                warnings.append((title, text))

        class FakeFileDialog:
            result = ("", "")

            @staticmethod
            def getSaveFileName(*args, **kwargs):
                return FakeFileDialog.result

        self._fake_dialog = FakeFileDialog
        self._orig = (extension.QMessageBox, extension.QFileDialog)
        extension.QMessageBox = FakeMessageBox
        extension.QFileDialog = FakeFileDialog
        self._tmp = TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)

    def tearDown(self):
        self.ext.QMessageBox, self.ext.QFileDialog = self._orig
        if self._stubbed:
            for name in ("PySide6", "PySide6.QtCore", "PySide6.QtGui",
                         "PySide6.QtWidgets"):
                sys.modules.pop(name, None)

    def _choose(self, path):
        self._fake_dialog.result = (str(path), "")

    def test_obj_save_failure_warns_instead_of_raising(self):
        self._choose(Path(self._tmp.name) / "missing-dir" / "model.obj")
        self.dlg._save_obj()  # OSError が漏れればここで落ちる
        self.assertEqual(len(self.warnings), 1)

    def test_glb_save_failure_warns_instead_of_raising(self):
        self._choose(Path(self._tmp.name) / "missing-dir" / "model.glb")
        self.dlg._save_glb()
        self.assertEqual(len(self.warnings), 1)

    def test_obj_save_success_still_writes(self):
        target = Path(self._tmp.name) / "model.obj"
        self._choose(target)
        self.dlg._save_obj()
        self.assertEqual(self.warnings, [])
        self.assertIn("FashionDesigner", target.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()

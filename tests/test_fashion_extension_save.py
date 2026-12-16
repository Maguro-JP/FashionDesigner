import ast
import os
import stat
import unittest
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / "atelier_extension/fashion_designer/extension.py"


class PartialWriter:
    def __init__(self, stream):
        self.stream = stream
        self.name = getattr(stream, "name", None)

    def __enter__(self):
        self.stream.__enter__()
        return self

    def __exit__(self, *args):
        return self.stream.__exit__(*args)

    def write(self, data):
        return self.stream.write(data[:4])

    def __getattr__(self, name):
        return getattr(self.stream, name)


class ModelSaveTest(unittest.TestCase):
    def exercise(self, format_, failure=None, symlink=False):
        tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
        selected = {"_save_obj", "_save_glb", "_write_model_atomic"}
        functions = [node for node in ast.walk(tree)
                     if isinstance(node, ast.FunctionDef) and node.name in selected]
        with TemporaryDirectory() as root:
            root = Path(root)
            dest = root / ("model." + format_)
            dest.write_bytes(b"existing model data")
            if os.name == "posix":
                dest.chmod(0o640)
            chosen = dest
            if symlink:
                chosen = root / "selected"
                try:
                    chosen.symlink_to(dest)
                except (OSError, NotImplementedError):
                    self.skipTest("symlinks unavailable")

            text = "# Model\nv 1 2 3\n"
            glb = b"glTF\x02\x00\x00\x00"
            expected = text.replace("\n", os.linesep).encode() if format_ == "obj" else glb
            warnings = []
            bindings = dict(os=os, stat=stat, Path=Path, NamedTemporaryFile=NamedTemporaryFile,
                            QFileDialog=SimpleNamespace(getSaveFileName=lambda *a: (str(chosen), "")),
                            QMessageBox=SimpleNamespace(warning=lambda *a: warnings.append(a[1])))
            exec(compile(ast.Module(body=functions, type_ignores=[]), str(SOURCE), "exec"), bindings)
            widget = SimpleNamespace(current_obj=lambda: text, current_glb=lambda: glb)
            if failure == "short":
                bindings["NamedTemporaryFile"] = lambda **kw: PartialWriter(NamedTemporaryFile(**kw))
                original_open = Path.open
                def open_partial(path, mode="r", *args, **kwargs):
                    stream = original_open(path, mode, *args, **kwargs)
                    return PartialWriter(stream) if path == dest and "w" in mode else stream
                with patch.object(Path, "open", open_partial):
                    bindings["_save_" + format_](widget)
            elif failure == "replace":
                with patch.object(os, "replace", side_effect=PermissionError("locked destination")):
                    bindings["_save_" + format_](widget)
            elif failure == "native-lock":
                import ctypes
                from ctypes import wintypes

                kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
                open_file = kernel32.CreateFileW
                open_file.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                      wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD,
                                      wintypes.HANDLE]
                open_file.restype = wintypes.HANDLE
                close_handle = kernel32.CloseHandle
                close_handle.argtypes = [wintypes.HANDLE]
                close_handle.restype = wintypes.BOOL
                # GENERIC_READ, FILE_SHARE_READ|FILE_SHARE_WRITE (no FILE_SHARE_DELETE),
                # OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL.
                handle = open_file(str(dest), 0x80000000, 0x3, None, 3, 0x80, None)
                if handle == ctypes.c_void_p(-1).value:
                    raise ctypes.WinError(ctypes.get_last_error())
                try:
                    bindings["_save_" + format_](widget)
                    self.assertEqual(dest.read_bytes(), b"existing model data")
                    self.assertEqual(warnings, ["保存できません"])
                    self.assertEqual(set(root.iterdir()), {dest})
                finally:
                    if not close_handle(handle):
                        raise ctypes.WinError(ctypes.get_last_error())
                bindings["_save_" + format_](widget)
                self.assertEqual(dest.read_bytes(), expected)
                self.assertEqual(warnings, ["保存できません"])
                self.assertEqual(set(root.iterdir()), {dest})
                return
            else:
                bindings["_save_" + format_](widget)
            self.assertEqual(set(root.iterdir()), {dest, chosen})
            self.assertEqual(dest.read_bytes(), b"existing model data" if failure else expected)
            self.assertEqual(warnings, ["保存できません"] if failure else [])
            if os.name == "posix":
                self.assertEqual(stat.S_IMODE(dest.stat().st_mode), 0o640)
            if symlink:
                self.assertTrue(chosen.is_symlink())

    def test_overwrite(self):
        for format_ in ("obj", "glb"):
            with self.subTest(format=format_):
                self.exercise(format_)

    def test_partial_write(self):
        for format_ in ("obj", "glb"):
            with self.subTest(format=format_):
                self.exercise(format_, "short")

    def test_replace_denied(self):
        for format_ in ("obj", "glb"):
            with self.subTest(format=format_):
                self.exercise(format_, "replace")

    def test_symlink(self):
        for format_ in ("obj", "glb"):
            with self.subTest(format=format_):
                self.exercise(format_, symlink=True)

    @unittest.skipUnless(os.name == "nt", "requires Windows file sharing semantics")
    def test_native_locked_destination_and_retry(self):
        for format_ in ("obj", "glb"):
            with self.subTest(format=format_):
                self.exercise(format_, "native-lock")

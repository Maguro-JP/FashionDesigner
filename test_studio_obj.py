"""studio.html の OBJ 書き出しが Python コア（mesh_core）と一致することの試験。

Studio の面の向きがコアと逆で、全面裏向き（符号付き体積が負）になっていた。
ページ内の純粋関数（area / inside / triangulate / buildObj）を node で実行し、
生成された OBJ の符号付き体積と各面の向きをコアの extruded_mesh と突き合わせる。
"""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

import mesh_core

ROOT = Path(__file__).resolve().parent
NODE = shutil.which("node")

FUNCTIONS = ("area", "inside", "triangulate", "buildObj")


def _extract_function(script, name):
    """`function name(...) { ... }` を波括弧の対応で切り出す（文字列内は読み飛ばす）。"""
    start = script.index(f"function {name}(")
    i = script.index("{", start)
    depth = 0
    quote = None
    while i < len(script):
        ch = script[i]
        if quote:
            if ch == "\\":
                i += 1
            elif ch == quote:
                quote = None
        elif ch in ("'", '"'):
            quote = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return script[start:i + 1]
        i += 1
    raise ValueError(f"function {name} is not closed")


def build_obj_via_node(poly, depth):
    html = (ROOT / "studio.html").read_text(encoding="utf-8")
    script = re.search(r"<script>(.*)</script>", html, re.S).group(1)
    parts = [_extract_function(script, name) for name in FUNCTIONS]
    driver = (
        "\nconst poly = JSON.parse(process.argv[1]);"
        "\nconst depth = Number(process.argv[2]);"
        "\nconst out = buildObj(poly, depth);"
        "\nif (out === null) { console.error('buildObj returned null'); process.exit(1); }"
        "\nconsole.log(out);"
    )
    proc = subprocess.run(
        [NODE, "-e", "\n".join(parts) + driver, json.dumps(poly), str(depth)],
        capture_output=True, text=True, timeout=30)
    if proc.returncode != 0:
        raise AssertionError(f"node failed: {proc.stderr.strip()[:400]}")
    return proc.stdout


def parse_obj(text):
    vertices, faces = [], []
    for line in text.splitlines():
        fields = line.split()
        if not fields:
            continue
        if fields[0] == "v":
            vertices.append(tuple(float(v) for v in fields[1:4]))
        elif fields[0] == "f":
            faces.append(tuple(int(v) - 1 for v in fields[1:]))
    return vertices, faces


def signed_volume(vertices, faces):
    total = 0.0
    for face in faces:
        for k in range(1, len(face) - 1):
            a, b, c = vertices[face[0]], vertices[face[k]], vertices[face[k + 1]]
            total += (a[0] * (b[1] * c[2] - b[2] * c[1])
                      - a[1] * (b[0] * c[2] - b[2] * c[0])
                      + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6
    return total


def core_signed_volume(points, depth):
    vertices, faces = mesh_core.extruded_mesh(points, depth)
    return signed_volume(vertices, faces)


@unittest.skipUnless(NODE, "node が無い環境では Studio の試験をしない")
class StudioObjOrientationTest(unittest.TestCase):
    def check_polygon(self, poly, depth=20.0):
        vertices, faces = parse_obj(build_obj_via_node(poly, depth))
        self.assertTrue(all(len(face) == 3 for face in faces),
                        "コアと同じく全面が三角形でなければならない")
        volume = signed_volume(vertices, faces)
        self.assertGreater(volume, 0)
        self.assertAlmostEqual(volume, core_signed_volume(poly, depth), places=3)
        # 内側の基準点は輪郭の面積重心（中深度）。頂点平均やメッシュ重心は
        # 凹んだ輪郭では面の平面上に乗ってしまい、外向き判定が 0 になる。
        n = len(poly)
        cross_sum = cx = cy = 0.0
        for i in range(n):
            x1, y1 = poly[i]
            x2, y2 = poly[(i + 1) % n]
            cross = x1 * y2 - x2 * y1
            cross_sum += cross
            cx += (x1 + x2) * cross
            cy += (y1 + y2) * cross
        centre = (cx / (3 * cross_sum), -cy / (3 * cross_sum), depth / 2)
        for face in faces:
            a, b, c = (vertices[i] for i in face)
            normal = ((b[1] - a[1]) * (c[2] - a[2]) - (b[2] - a[2]) * (c[1] - a[1]),
                      (b[2] - a[2]) * (c[0] - a[0]) - (b[0] - a[0]) * (c[2] - a[2]),
                      (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))
            middle = tuple((a[i] + b[i] + c[i]) / 3 for i in range(3))
            outward = sum(normal[i] * (middle[i] - centre[i]) for i in range(3))
            self.assertGreater(outward, 0, f"face {face} does not point outward")

    def test_positive_area_rectangle(self):
        self.check_polygon([[0, 0], [40, 0], [40, 30], [0, 30]])

    def test_negative_area_rectangle(self):
        self.check_polygon([[0, 0], [0, 30], [40, 30], [40, 0]])

    def test_concave_polygon_both_windings(self):
        shape = [[0, 0], [40, 0], [40, 20], [20, 20], [20, 40], [0, 40]]
        self.check_polygon(shape)
        self.check_polygon(shape[::-1])


if __name__ == "__main__":
    unittest.main()

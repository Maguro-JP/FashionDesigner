"""studio.html の寸法入力に JS 側の上限が効くことの試験。

入力欄の max 属性（横幅 5000mm・厚み 1000mm）は手入力では効かず、
999999mm 等がそのまま生成に使われていた。scaled() と depthMm() を
node で実行し、上限でクランプされることを確かめる。
"""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

from test_studio_obj import _extract_function

ROOT = Path(__file__).resolve().parent
NODE = shutil.which("node")

DRIVER = r"""
const __values = { widthmm: '999999', depthmm: '999999' };
const $ = id => ({ value: __values[id] });
let vertices = [[0, 0], [100, 0], [100, 50], [0, 50]];
const pts = scaled();
console.log(JSON.stringify({
  maxX: Math.max(...pts.map(p => p[0])),
  depth: depthMm(),
}));
"""


@unittest.skipUnless(NODE, "node が無い環境では Studio の試験をしない")
class StudioDimensionLimitTest(unittest.TestCase):
    def test_oversized_dimensions_are_clamped(self):
        html = (ROOT / "studio.html").read_text(encoding="utf-8")
        script = re.search(r"<script>(.*)</script>", html, re.S).group(1)
        parts = [_extract_function(script, name)
                 for name in ("scaled", "depthMm")]
        proc = subprocess.run(
            [NODE, "-e", "\n".join(parts) + DRIVER],
            capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stderr.strip()[:400])
        result = json.loads(proc.stdout.strip().splitlines()[-1])
        self.assertEqual(result["maxX"], 5000)
        self.assertEqual(result["depth"], 1000)


if __name__ == "__main__":
    unittest.main()

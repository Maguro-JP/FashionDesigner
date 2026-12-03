"""image-to-pattern.html の輪郭抽出（extract）が、奇数座標だけにある
連結成分も拾うことの試験。

種走査が 2px 間引きだったため、x が奇数の 1px 縦線（100px 長）は種に
当たらず「輪郭が見つかりません」になっていた。ページのスクリプトを
node 上で最小の DOM スタブと合成画像（白背景に黒の縦線）で実行する。
"""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NODE = shutil.which("node")
W = H = 700

STUBS = r"""
const __data = new Uint8ClampedArray(700 * 700 * 4).fill(255);
// 奇数 x=1 の 1px 縦線（y=100..199 の 100px）を黒で描く
for (let y = 100; y < 200; y++) {
  const i = (y * 700 + 1) * 4;
  __data[i] = __data[i + 1] = __data[i + 2] = 0;
  __data[i + 3] = 255;
}
const __ctx2d = {
  fillStyle: '', strokeStyle: '', lineWidth: 1,
  clearRect() {}, fillRect() {}, drawImage() {}, beginPath() {},
  moveTo() {}, lineTo() {}, closePath() {}, stroke() {}, fill() {},
  arc() {}, getImageData() { return { data: __data }; },
};
const __els = {};
function __el(id) {
  if (!__els[id]) __els[id] = {
    value: '65', textContent: '', style: {},
    addEventListener() {}, getContext() { return __ctx2d; },
  };
  return __els[id];
}
const document = {
  getElementById: __el,
  createElement() { return { width: 0, height: 0, getContext() { return __ctx2d; } }; },
};
"""

DRIVER = r"""
img = { width: 700, height: 700 };
extract();
console.log(JSON.stringify({
  status: document.getElementById('status').textContent,
  points: points.length,
}));
"""


@unittest.skipUnless(NODE, "node が無い環境ではブラウザ側の試験をしない")
class ExtractOddLineTest(unittest.TestCase):
    def test_vertical_line_on_odd_x_is_found(self):
        html = (ROOT / "image-to-pattern.html").read_text(encoding="utf-8")
        script = re.search(r"<script>(.*)</script>", html, re.S).group(1)
        proc = subprocess.run(
            [NODE, "-e", STUBS + script + DRIVER],
            capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stderr.strip()[:400])
        result = json.loads(proc.stdout.strip().splitlines()[-1])
        self.assertGreater(result["points"], 0,
                           f"輪郭が抽出されなかった: {result['status']}")
        self.assertIn("抽出しました", result["status"])


if __name__ == "__main__":
    unittest.main()

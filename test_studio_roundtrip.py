"""Studio の形状JSON読み込み・再書き出しを、ページの操作ハンドラで検査する。"""
import json
import re
import subprocess
import unittest

from test_studio_obj import NODE, ROOT


DRIVER = r"""
const vm = require('node:vm');
const elements = new Map();
const downloads = [];
const context = new Proxy({}, { get: () => () => {} });
function element(id) {
    if (!elements.has(id)) {
        elements.set(id, {
            getContext: () => context,
            getBoundingClientRect: () => ({ left: 0, top: 0, width: 640, height: 640 }),
            setPointerCapture: () => {},
            value: id === 'widthmm' ? '500' : '',
        });
    }
    return elements.get(id);
}
vm.runInNewContext(process.argv[1], {
    document: {
        getElementById: element,
        createElement: () => ({ click() {} }),
    },
    sessionStorage: { getItem: () => null },
    URL: { createObjectURL: blob => { downloads.push(JSON.parse(blob)); return ''; } },
    Blob: function (parts) { return new String(parts.join('')); },
    setTimeout: () => {},
});
async function load(data) {
    await element('import').onchange({ target: { files: [{ text: async () => JSON.stringify(data) }] } });
}
function save() {
    element('json').onclick();
    return downloads.at(-1);
}
(async () => {
    const data = {
        schema: 'fashiondesigner.shape.v2', unit: 'mm',
        points: [[-7.25, 10.12345], [130.125, 10.12345], [121.4444, 291.56789], [-7.25, 250.3]],
    };
    await load(data);
    const width = Number(element('widthmm').value);
    const roundtrip = save();
    const canvas = element('canvas');
    canvas.onpointerdown({ clientX: 50, clientY: 50, pointerId: 1 });
    canvas.onpointermove({ clientX: 58, clientY: 59 });
    canvas.onpointerup();
    const edited = save();
    element('undo').onclick();
    const undone = save();
    element('widthmm').value = '321';
    const resized = save();
    console.log(JSON.stringify({ data, width, roundtrip, edited, undone, resized }));
})().catch(error => { console.error(error); process.exitCode = 1; });
"""


@unittest.skipUnless(NODE, "node が無い環境では Studio の試験をしない")
class StudioRoundTripTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        html = (ROOT / "studio.html").read_text(encoding="utf-8")
        script = re.search(r"<script>(.*)</script>", html, re.S).group(1)
        proc = subprocess.run(
            [NODE, "-e", DRIVER, script], capture_output=True, text=True,
            timeout=30, check=True,
        )
        cls.result = json.loads(proc.stdout)

    def test_import_restores_measured_width(self):
        self.assertEqual(self.result["width"], 137.375)

    def test_untouched_outline_keeps_exact_coordinates(self):
        self.assertEqual(self.result["roundtrip"], self.result["data"])

    def test_vertex_edit_and_undo(self):
        original = self.result["data"]["points"]
        edited = self.result["edited"]["points"]
        self.assertGreater(edited[0][0], original[0][0])
        self.assertGreater(edited[0][1], original[0][1])
        self.assertEqual(edited[1:], original[1:])
        self.assertEqual(self.result["undone"], self.result["data"])

    def test_explicit_width_change_resizes_outline(self):
        xs = [p[0] for p in self.result["resized"]["points"]]
        self.assertAlmostEqual(max(xs) - min(xs), 321)


if __name__ == "__main__":
    unittest.main()

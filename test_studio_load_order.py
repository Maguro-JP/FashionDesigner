"""Studio の実入力ハンドラーに、完了順だけを制御した応答を渡す。"""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NODE = shutil.which("node")

DRIVER = r"""
const vm = require('node:vm');
const assert = require('node:assert/strict');
const script = JSON.parse(process.argv[1]);
const valid = {schema: 'fashiondesigner.shape.v2', points: [[0, 0], [22, 0], [0, 31]]};
const fail = '画像を読み込めません';
const imgOK = '画像を読み込みました。輪郭を抽出してください。';
function open(initial) {
  const images = [], revoked = [], elements = {};
  const drawing = {getImageData: () => ({data: new Uint8Array(640 * 640 * 4)})};
  const g = new Proxy(drawing, {get(o,k) {return o[k] || (()=>{})}});
  const document = {
    getElementById(id) { return elements[id] ||= {textContent: '', getContext:()=>g}; },
    createElement() { return {kind:'sample', getContext:()=>g}; },
  };
  const sandbox = vm.createContext({document, Image: function(){images.push(this)},
    URL: {createObjectURL: f=>f.name, revokeObjectURL:u=>revoked.push(u)},
    sessionStorage: {getItem:()=>initial, removeItem:()=>{}},
  });
  vm.runInContext(script, sandbox);
  const get = () => vm.runInContext('({source, vertices, history, text: $("status").textContent})',sandbox);
  const choose = name => elements.upload.onchange({target:{files:[{name}]}});
  const input = text => elements.import.onchange({target:{files:[{text}]}});
  return {images,revoked,get,choose,input, sample:()=>elements.sample.onclick()};
}
const cases = {
  'newer image then older success'() {
    const x=open(); x.choose('A'); x.choose('B'); x.images[1].onload();
    x.images[0].onload(); assert.equal(x.get().source,x.images[1]); assert.equal(x.get().text,imgOK);
    assert.deepEqual(x.revoked.sort(),['A','B']);
  },
  'newer image then older failure'() {
    const x=open(); x.choose('A'); x.choose('B'); x.images[1].onload(); x.images[0].onerror();
    assert.equal(x.get().source,x.images[1]); assert.equal(x.get().text,imgOK);
    assert.deepEqual(x.revoked.sort(),['A','B']);
  },
  'newer failure does not admit older success'() {
    const x=open(); x.sample(); const src=x.get().source;
    x.choose('A'); x.choose('B'); x.images[1].onerror(); x.images[0].onload();
    assert.equal(x.get().source,src); assert.equal(x.get().text,fail);
    assert.deepEqual(x.revoked.sort(),['A','B']);
  },
  'sample preserves active document'() {
    const x=open(); x.choose('A'); x.sample();
    const src=x.get().source; x.images[0].onload(); assert.equal(x.get().source,src);
    assert.equal(x.get().source.kind,'sample'); assert.deepEqual(x.revoked,['A']);
  },
  async 'JSON edit beats image'() {
    const x=open(); x.choose('A'); await x.input(async()=>JSON.stringify(valid));
    const before=x.get(); x.images[0].onload();
    assert.equal(x.get().source,null); assert.equal(x.get().text,'形状JSONを読み込みました');
    assert.equal(x.get().vertices,before.vertices); assert.equal(x.get().history,before.history);
    assert.deepEqual(x.revoked,['A']);
  },
  async 'older JSON neither restores document nor alters status'() {
    const x=open(); let resolve; const p=x.input(()=>new Promise(r=>resolve=r));
    x.choose('newest'); x.images[0].onload(); resolve(JSON.stringify(valid)); await p;
    assert.equal(x.get().source,x.images[0]); assert.equal(x.get().text,imgOK);
  },
  'delayed transferred image cannot undo manual choice'() {
    const x=open('data:image/png;base64,example'); x.choose('manual'); x.images[1].onload();
    x.images[0].onload(); assert.equal(x.get().source,x.images[1]); assert.equal(x.get().text,imgOK);
    assert.deepEqual(x.revoked,['manual']);
  },
  'single request still succeeds'() {
    const x=open(); x.choose('one'); x.images[0].onload();
    assert.equal(x.get().source,x.images[0]); assert.equal(x.get().text,imgOK);
    assert.deepEqual(x.revoked,['one']);
  },
};
(async()=>{await cases[process.argv[2]]()})().catch(e=>{console.error(e);process.exitCode=1});
"""


@unittest.skipUnless(NODE, "Node.js が必要")
class StudioLoadOrderTest(unittest.TestCase):
    def test_latest_input_owns_document_status_and_history(self):
        html = (ROOT / "studio.html").read_text(encoding="utf-8")
        script = re.search(r"<script>(.*)</script>", html, re.S).group(1)
        cases = (
            "newer image then older success",
            "newer image then older failure",
            "newer failure does not admit older success",
            "sample preserves active document",
            "JSON edit beats image",
            "older JSON neither restores document nor alters status",
            "delayed transferred image cannot undo manual choice",
            "single request still succeeds",
        )
        for case in cases:
            with self.subTest(case=case):
                result = subprocess.run([NODE, "-e", DRIVER, json.dumps(script), case],
                                        capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()

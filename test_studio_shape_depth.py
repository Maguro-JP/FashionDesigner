"""Exercise the Studio JSON import/export handlers from the shipped page."""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

NODE = shutil.which("node")
ROOT = Path(__file__).resolve().parent


@unittest.skipUnless(NODE, "Node is required to run Studio JavaScript")
class StudioShapeDepthTest(unittest.TestCase):
    def test_depth_round_trip_legacy_invalid_and_undo(self):
        html = (ROOT / "studio.html").read_text(encoding="utf-8")
        script = re.search(r"<script>(.*)</script>", html, re.S).group(1)
        harness = r"""
const context = new Proxy({}, {get:()=>()=>{}});
const controls = {};
const document = {getElementById(key){return controls[key]??={getContext:()=>context};}};
const sessionStorage = {getItem:()=>null};
const out = [];
"""
        cases = r"""
download=(_name,_type,content)=>out.push(JSON.parse(content));
const shape={schema:'fashiondesigner.shape.v2',unit:'mm',points:[[0,0],[100,0],[0,200]],depth:73.25};
const load=d=>$('import').onchange({target:{files:[{text:async()=>JSON.stringify(d)}]}});
const run=async()=>{
  $('widthmm').value='100';
  $('depthmm').value='11';
  await load(shape);
  $('json').onclick();
  const valid=Number($('depthmm').value);
  $('undo').onclick();
  const undo=Number($('depthmm').value);
  const legacy={...shape};
  delete legacy.depth;
  $('depthmm').value='37';
  await load(legacy);
  const old=Number($('depthmm').value);
  await load({...shape,depth:'73.25'});
  const rejected=$('status').textContent.includes('正しくありません');
  console.log(JSON.stringify({saved:out[0].depth??null,valid,undo,old,rejected,
                              afterInvalid:Number($('depthmm').value)}));
};
run().catch(e=>{console.error(e);process.exitCode=1});
"""
        proc = subprocess.run([NODE, "-e", harness + script + cases],
                              capture_output=True, text=True, timeout=20, check=True)
        self.assertEqual(json.loads(proc.stdout),
                         dict(saved=73.25, valid=73.25, undo=11, old=37,
                              rejected=True, afterInvalid=37))


if __name__ == "__main__":
    unittest.main()

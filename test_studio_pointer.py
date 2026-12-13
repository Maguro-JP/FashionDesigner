"""Run the real Studio canvas handlers with a minimal DOM and pointer inputs."""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NODE = shutil.which("node")
DOM = r"""
const elements = new Map();
const context = new Proxy({}, {get: () => () => undefined});
globalThis.document = {
  getElementById(id) {
    if (!elements.has(id)) elements.set(id, {
      getContext: () => context,
      getBoundingClientRect: () => ({left: 0, top: 0, width: 640, height: 640}),
      setPointerCapture: () => undefined,
    });
    return elements.get(id);
  },
};
"""
DRIVER = r"""
const equal=(a,b,msg)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(msg)};
const dispatch=(name,x,y,overrides={})=>{const r=cv.getBoundingClientRect();cv['on'+name]?.({clientX:r.left+x*r.width/N,clientY:r.top+y*r.height/N,button:0,isPrimary:true,pointerId:1,...overrides})};
const original=[[100,100],[300,100],[300,300],[100,300]];
const moved=[[120,130],[300,100],[300,300],[100,300]];
function resetContour(){vertices=original.map(p=>p.slice());history=[];drag=-1;if(typeof dragPointer!=='undefined')dragPointer=null;render()}
function result(name,fn){resetContour();try{fn();report.push([name,'pass'])}catch(e){report.push([name,e.message])}}
const report=[];
result('secondary mouse buttons do not make edits or history',()=>{
  dispatch('pointerdown',200,100,{button:2});dispatch('pointerup',200,100,{button:2});
  dispatch('pointerdown',100,100,{button:1});dispatch('pointermove',120,130);dispatch('pointerup',120,130,{button:1});
  equal(vertices,original,'non-primary button changed contour');equal(history.length,0,'dirty undo');
});
result('primary edge click adds one point and undo restores',()=>{
  dispatch('pointerdown',200,100);dispatch('pointerup',200,100);
  equal(vertices,[original[0],[200,100],...original.slice(1)],'expected one vertex');
  $('undo').onclick();equal(vertices,original,'undo did not restore');
});
result('secondary touch cannot add points or steal the primary drag',()=>{
  const other={pointerId:2,isPrimary:false,pointerType:'touch'};
  dispatch('pointerdown',200,100,other);
  dispatch('pointerdown',100,100,{pointerType:'touch'});
  dispatch('pointerdown',300,300,other);dispatch('pointermove',230,280,other);dispatch('pointercancel',230,280,other);
  dispatch('pointermove',120,130,{pointerType:'touch'});dispatch('pointerup',120,130,{pointerType:'touch'});
  equal(vertices,moved,'foreign touch changed or ended drag');equal(history.length,1,'extra undo steps');
  $('undo').onclick();equal(vertices,original,'undo did not restore');
});
result('primary pen cancel ends its edit but leaves one undo',()=>{
  const pen={pointerId:8,pointerType:'pen'};dispatch('pointerdown',100,100,pen);
  dispatch('pointermove',120,130,pen);dispatch('pointercancel',120,130,pen);
  dispatch('pointermove',190,170,pen);
  equal(vertices,moved,'pen move after cancel changed outline');equal(history.length,1,'not one undo');
  $('undo').onclick();equal(vertices,original,'undo did not restore');
});
result('lost capture ends drag and allows next primary gesture',()=>{
  dispatch('pointerdown',100,100);dispatch('pointermove',120,130);dispatch('lostpointercapture',120,130);
  dispatch('pointermove',190,170);
  equal(vertices,moved,'stale move after capture loss');dispatch('pointerdown',205,115,{pointerId:9});
  equal(vertices.length,5,'next edit did not start');
});
console.log(JSON.stringify(report));
"""


@unittest.skipUnless(NODE, "Node is required for the Studio handler tests")
class StudioPointerTest(unittest.TestCase):
    def test_canvas_pointer_gestures(self):
        html = (ROOT / "studio.html").read_text(encoding="utf-8")
        script = re.search(r"<script>(.*?)</script>", html, re.S).group(1)
        proc = subprocess.run(
            [NODE], input=DOM + "\n" + script + "\n" + DRIVER,
            capture_output=True, text=True, timeout=30, check=True,
        )
        for name, result in json.loads(proc.stdout):
            with self.subTest(name=name):
                self.assertEqual(result, "pass")


if __name__ == "__main__":
    unittest.main()

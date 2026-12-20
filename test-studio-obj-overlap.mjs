import assert from 'node:assert/strict';
import fs from 'node:fs';
const html=fs.readFileSync(new URL('./studio.html', import.meta.url),'utf8');

const script=html.match(/<script>([\s\S]*?)<\/script>/)[1];
const exercise=Function('document','sessionStorage','Blob','URL','setTimeout','cases',script+
"\nreturn cases.map(poly=>{vertices=poly; $('obj').onclick();return $('status').textContent;});");
const elements={}, blobs=[];
const get=id=>elements[id]??=(id==='canvas'?{getContext:()=>({fillRect(){}})}:{value:id==='widthmm'?300:20});
const cases=[
  [[0,0],[0,300],[200,200],[200,300],[300,0],[0,100]],
  [[100,0],[300,200],[0,100],[300,300],[0,200],[0,0]],
  [[0,0],[150,0],[300,0],[300,300],[0,300]],
  [[0,0],[100,0],[100,100],[200,100],[200,0],[300,0],[300,300],[0,300]],
];
const statuses=exercise({getElementById:get,createElement:()=>({click(){}})},
  {getItem:()=>null},class {constructor(c){blobs.push(c[0]);}}, {createObjectURL:()=>''},()=>{},cases);
for(const status of statuses.slice(0,2)) assert.match(status,/輪郭が交差/);
for(const status of statuses.slice(2)) assert.match(status,/OBJを出力/);
assert.equal(blobs.length,2);
for (const [i, obj] of blobs.entries()) {
  const vertices=[],faces=[];
  for(const l of obj.split('\n')){
    if(l.startsWith('v ')) vertices.push(l.slice(2).split(' ').map(Number));
    if(l.startsWith('f ')) faces.push(l.slice(2).split(' ').map(n=>Number(n)-1));
  }
  assert.equal(faces.length,4*cases[i+2].length-4);
  for(const [a,b,c] of faces.map(f=>f.map(v=>vertices[v]))) {
    const u=b.map((x,i)=>x-a[i]),v=c.map((x,i)=>x-a[i]);
    const cross=u.map((_,i)=>u[(i+1)%3]*v[(i+2)%3]-u[(i+2)%3]*v[(i+1)%3]);
    assert.ok(Math.hypot(...cross)>0,'OBJ triangle has zero area');
  }
}

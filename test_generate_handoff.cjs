const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const script = fs.readFileSync(path.join(__dirname, 'generate.html'), 'utf8')
  .match(/<script>([\s\S]*)<\/script>/)[1];
const ok = image => ({ok: true, json: async () => ({image})});
const failure = {ok: false, json: async () => ({error: 'backend unavailable'})};
const A = 'data:image/png;base64,A', B = 'data:image/png;base64,B';

async function run() {
  const els = {prompt:{value:'coat'},go:{},open:{disabled:true},status:{},preview:{}};
  const location = {}, saved = {};
  const pending = [];
  new Function('document','fetch','sessionStorage','location',script)(
    {getElementById: id => els[id]},
    () => new Promise(resolve => pending.push(resolve)),
    {setItem: (key, value) => saved[key] = value},
    location);
  async function submit(result) {
    const work = els.go.onclick();
    assert.equal(els.go.disabled, true);
    assert.equal(els.open.disabled, true);
    pending.shift()(result);
    await work;
    assert.equal(els.go.disabled, false);
  }
  await submit(failure);
  assert.equal(els.open.disabled, true, 'no existing image means no handoff');
  await submit(ok(A));
  assert.equal(els.open.disabled, false);
  await submit(failure);
  assert.equal(els.preview.src, A);
  assert.equal(els.open.disabled, false, 'failure must not strand the visible image');
  els.open.onclick();
  assert.equal(saved['fashiondesigner.generatedImage'], A);
  assert.equal(location.href, './studio.html');
  await submit(ok(B));
  els.open.onclick();
  assert.equal(saved['fashiondesigner.generatedImage'], B);
}

module.exports = run;
if (require.main === module) run().catch(error => {
  console.error(error);
  process.exitCode = 1;
});

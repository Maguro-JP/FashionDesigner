import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import { mkdtemp, mkdir, readFile, readdir, rm, writeFile } from "node:fs/promises";
import { registerHooks } from "node:module";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";

// Resolve NodeNext's .js specifiers to TypeScript source for this dependency-free test.
const src = new URL("../src/", import.meta.url).href;
const hook = registerHooks({
  resolve(specifier, context, next) {
    if (context.parentURL?.startsWith(src) && specifier.startsWith(".") && specifier.endsWith(".js")) {
      const url = new URL(specifier.replace(/\.js$/, ".ts"), context.parentURL);
      if (url.href.startsWith(src) && existsSync(url)) return next(url.href, context);
    }
    return next(specifier, context);
  },
});
const { writeOutputs } = await import("../src/output.ts");
hook.deregister();

const original = JSON.parse(await readFile(new URL("../fixtures/street-outfit.spec.json", import.meta.url), "utf8"));
const first = original.items[0];
const spec = { ...original, items: [{ ...first, name: "new garment" }] };
const front = `${first.id}-front.svg`;
const back = `${first.id}-back.svg`;
const old = ["spec.json", front, "techpack.html", "keep.txt"];

async function area(t) {
  const out = await mkdtemp(join(tmpdir(), "fashion-stage-test-"));
  t.after(() => rm(out, { recursive: true, force: true }));
  for (const name of old) await writeFile(join(out, name), `old:${name}`);
  return out;
}

test("refuses an occupied non-file destination without doing partial writes", async t => {
  const out = await area(t);
  await mkdir(join(out, back));
  const note = join(out, back, "keep-inside.txt");
  await writeFile(note, "keep inside");
  await assert.rejects(writeOutputs(spec, out));
  for (const name of old) assert.equal(await readFile(join(out, name), "utf8"), `old:${name}`);
  assert.equal(await readFile(note, "utf8"), "keep inside");
  assert.deepEqual((await readdir(out)).sort(), [...old, back].sort());
});

test("invalid later item leaves all old artifacts unchanged", async t => {
  const out = await area(t);
  const bad = { ...spec, items: [...spec.items, { ...first, id: "../bad-item" }] };
  await assert.rejects(writeOutputs(bad, out));
  for (const name of old) assert.equal(await readFile(join(out, name), "utf8"), `old:${name}`);
  assert.deepEqual((await readdir(out)).sort(), [...old].sort());
});

test("updates the complete output and keeps unrelated files", async t => {
  const out = await area(t);
  await writeFile(join(out, back), "old back");
  assert.equal(await writeOutputs(spec, out), out);
  assert.deepEqual(JSON.parse(await readFile(join(out, "spec.json"), "utf8")), spec);
  for (const name of [front, back]) assert.match(await readFile(join(out, name), "utf8"), /<svg\b/);
  assert.match(await readFile(join(out, "techpack.html"), "utf8"), /new garment/);
  assert.equal(await readFile(join(out, "keep.txt"), "utf8"), "old:keep.txt");
  assert.deepEqual((await readdir(out)).sort(), [...old, back].sort());
});

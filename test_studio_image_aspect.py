"""Regression: rectangular image uploads keep their proportions in Studio."""
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NODE = shutil.which("node")

DRIVER = r"""
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import vm from "node:vm";
import { it } from "node:test";

// Exercise the served Studio handlers. Pixel shim uses a non-white source
// background, so letterbox margins cannot pass as the extracted silhouette.
const html = process.env.STUDIO_HTML ?? readFileSync(resolve("studio.html"), "utf8");
const script = html.match(/<script>([\s\S]*?)<\/script>/)[1];
function studioFixture() {
  const elements = new Map();
  const canvas = () => {
    let bounds = [0, 0, 0, 0];
    const ctx = {
      fillRect() {}, beginPath() {}, lineTo() {}, moveTo() {},
      closePath() {}, stroke() {}, arc() {}, fill() {},
      drawImage(_image, ...rect) { bounds = rect; },
      getImageData(_x, _y, width, height) {
        const [dx, dy, dw, dh] = bounds;
        const data = new Uint8ClampedArray(width * height * 4);
        for (let y = 0; y < height; y++) for (let x = 0; x < width; x++) {
          const u = (x - dx + .5) / dw, v = (y - dy + .5) / dh;
          const inside = u >= 0 && v >= 0 && u < 1 && v < 1;
          const foreground = u >= .25 && u < .75 && v >= .25 && v < .75;
          const shade = foreground ? 30 : inside ? 160 : 255;
          const i = 4 * (y * width + x);
          data[i] = data[i + 1] = data[i + 2] = shade;
          data[i + 3] = 255;
        }
        return { data };
      },
    };
    return { getContext: () => ctx, rect: () => bounds, toBlob: cb => cb(new Blob([JSON.stringify(bounds)])) };
  };
  const read = id => {
    if (!elements.has(id)) elements.set(id, id === "canvas" ? canvas() : {
      value: ({ threshold: 55, simplify: 2, widthmm: 500 })[id],
    });
    return elements.get(id);
  };
  const downloads = new Map();
  let blob, meshRequest;
  const document = {
    getElementById: read,
    createElement: name => name === "canvas" ? canvas() : {
      click() { downloads.set(this.download, blob); },
    },
  };
  const context = vm.createContext({
    document, Blob, URL: { createObjectURL(v) { blob = v; }, revokeObjectURL() {} },
    setTimeout() {},
    async fetch(path, options) {
      assert.equal(path, "/api/mesh");
      meshRequest = JSON.parse(options.body);
      return { ok: true, blob: async () => new Blob(["mock GLB"]) };
    },
  });
  vm.runInContext(script, context);
  return { context, read, downloads, request: () => meshRequest };
}
for (const [width, height] of [[400, 200], [200, 400], [400, 400]]) {
  it(`preserves ${width}×${height} image proportions from Studio to JSON and PNG`, async () => {
    const { context, read, downloads, request } = studioFixture();
    context.sourceImage = { naturalWidth: width, naturalHeight: height, width: 160, height: 160 };
    vm.runInContext("loadImage(sourceImage)", context);
    read("trace").onclick();
    read("json").onclick();
    const { points } = JSON.parse(await downloads.get("fashion-shape.json").text());
    const xs = points.map(p => p[0]), ys = points.map(p => p[1]);
    const span = list => Math.max(...list) - Math.min(...list);
    assert.equal(span(xs), 500);
    assert.equal(span(ys), 500 * height / width);
    const box = read("canvas").rect();
    assert.equal(box[2] / box[3], width / height);
    read("svg").onclick();
    const svg = await downloads.get("fashion-pattern.svg").text();
    assert.ok(svg.includes(`width="500mm" height="${500 * height / width}mm"`));
    read("obj").onclick();
    const obj = await downloads.get("fashion-extrusion.obj").text();
    const vertices = obj.split("\n").filter(line => line.startsWith("v ")).map(line => line.slice(2).split(" ").map(Number));
    assert.equal(span(vertices.map(v => v[0])), 500);
    assert.equal(span(vertices.map(v => v[1])), 500 * height / width);
    await read("glb").onclick();
    assert.deepEqual(request().points, points);
    read("png-export").onclick();
    assert.deepEqual(JSON.parse(await downloads.get("fashion-source.png").text()), box);
  });
}
"""


@unittest.skipUnless(NODE, "node が無い環境では Studio の試験をしない")
class StudioImageAspectTest(unittest.TestCase):
    def test_rectangular_upload_preview_trace_and_exports(self):
        proc = subprocess.run(
            [NODE, "--input-type=module", "-e", DRIVER], cwd=ROOT,
            capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

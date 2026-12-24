import { describe, it, expect } from "vitest";
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { FlatParams, GarmentSpec, type Garment } from "../src/schema.js";
import { renderFlatSvg } from "../src/render/flat.js";

/**
 * AtelIer の中で平面図を作る flat_core.py（Python）は、src/render の形をそのまま写している。
 * 片方だけを直すと、同じ仕様から違う平面図が出るので、1 文字も違わないことを確かめる。
 */
const CORE = "atelier_extension/fashion_designer/flat_core.py";
const PYTHON = process.platform === "win32" ? "python" : "python3";
const spec = GarmentSpec.parse(JSON.parse(readFileSync("fixtures/street-outfit.spec.json", "utf8")));
const base = spec.items[0]!;

/** 型ごとに、項目を 1 つずつ変えた物と、決まった種で全部の項目を混ぜた物 */
function flats(): FlatParams[] {
  let seed = 7;
  const pick = <T>(xs: readonly T[]): T => xs[(seed = (seed * 1103515245 + 12345) % 2147483648) % xs.length]!;
  const out: FlatParams[] = [];
  for (const option of FlatParams.options) {
    const fields: [string, readonly unknown[]][] = [];
    for (const [key, raw] of Object.entries(option.shape as Record<string, any>)) {
      if (key === "template") continue;
      const field = raw.type === "optional" ? raw.unwrap() : raw;
      const options = field.options ?? (field.type === "number" ? [0, 1, 2] : field.type === "boolean" ? [false, true] : ["x"]);
      fields.push([key, raw.type === "optional" ? [undefined, ...options] : options]);
    }
    const template = option.shape.template.value;
    const first = Object.fromEntries(fields.map(([k, v]) => [k, v[0]]));
    for (const [k, values] of fields) for (const v of values) out.push(FlatParams.parse({ template, ...first, [k]: v }));
    for (let i = 0; i < 150; i++) out.push(FlatParams.parse({ template, ...Object.fromEntries(fields.map(([k, v]) => [k, pick(v)])) }));
  }
  return out;
}

describe("flat_core.py", () => {
  it("draws the same flats as src/render, character for character", () => {
    const sizes = [[], [{ point: "身幅", valueCm: 61.3, tolerance: 1 }, { point: "Body length HPS", valueCm: 73.7, tolerance: 1 }, { point: "袖丈", valueCm: 41.9, tolerance: 1 }]];
    const garments: Garment[] = [
      ...spec.items,
      { ...base, name: `<"R&D's">`, colors: [{ name: "x", hex: "red" }] },
      ...flats().flatMap((flat) => (flat.template === "top" ? sizes : [[]]).map((measurements) => ({ ...base, flat, measurements }))),
    ];
    const jobs = garments.flatMap((garment) => (["front", "back"] as const).map((view) => ({ garment, view })));
    const drawn = JSON.parse(execFileSync(PYTHON, [CORE], { input: JSON.stringify(jobs), encoding: "utf8", maxBuffer: 1 << 28 })) as string[];
    expect(drawn.length).toBe(jobs.length);
    const differ = jobs.filter((job, i) => drawn[i] !== renderFlatSvg(job.garment, job.view));
    expect(differ.map((job) => ({ view: job.view, flat: job.garment.flat }))).toEqual([]);
  });
});

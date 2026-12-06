import { mkdir, writeFile } from "node:fs/promises";
import { join, resolve, sep } from "node:path";
import type { GarmentSpec } from "./schema.js";
import { renderFlatSvg } from "./render/flat.js";
import { renderTechPack } from "./render/techpack.js";

/** File names are built from garment ids, so an id must never be able to
 *  point outside the output directory (the schema enforces kebab-case, and
 *  this is the second line of defence for specs that bypass parsing). */
function flatPath(outDir: string, id: string, view: string): string {
  const path = resolve(join(outDir, `${id}-${view}.svg`));
  if (!path.startsWith(resolve(outDir) + sep)) {
    throw new Error(`garment id ${JSON.stringify(id)} would write outside the output directory`);
  }
  return path;
}

export async function writeOutputs(spec: GarmentSpec, outDir: string) {
  await mkdir(outDir, { recursive: true });
  await writeFile(join(outDir, "spec.json"), JSON.stringify(spec, null, 2));
  for (const g of spec.items) {
    await writeFile(flatPath(outDir, g.id, "front"), renderFlatSvg(g, "front"));
    await writeFile(flatPath(outDir, g.id, "back"), renderFlatSvg(g, "back"));
  }
  await writeFile(join(outDir, "techpack.html"), renderTechPack(spec));
  return outDir;
}

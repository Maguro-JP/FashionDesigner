import { lstat, mkdir, mkdtemp, rename, rm, writeFile } from "node:fs/promises";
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

async function checkDestination(path: string) {
  const info = await lstat(path).catch((error: NodeJS.ErrnoException) => {
    if (error.code !== "ENOENT") throw error;
    return undefined;
  });
  if (info && !info.isFile()) {
    throw new Error(`output destination is not a regular file: ${path}`);
  }
}

export async function writeOutputs(spec: GarmentSpec, outDir: string) {
  const files: Array<{ path: string; data: string }> = [
    { path: join(outDir, "spec.json"), data: JSON.stringify(spec, null, 2) },
  ];
  for (const g of spec.items) {
    files.push({ path: flatPath(outDir, g.id, "front"), data: renderFlatSvg(g, "front") });
    files.push({ path: flatPath(outDir, g.id, "back"), data: renderFlatSvg(g, "back") });
  }
  files.push({ path: join(outDir, "techpack.html"), data: renderTechPack(spec) });

  await mkdir(outDir, { recursive: true });
  for (const file of files) await checkDestination(file.path);
  const stage = await mkdtemp(join(outDir, ".fashion-output-"));
  try {
    for (const [i, file] of files.entries()) {
      await writeFile(join(stage, String(i)), file.data, { flag: "wx" });
    }
    for (const file of files) await checkDestination(file.path);
    // Each rename publishes a whole file, but the batch is not transactional
    // once renames begin (e.g. a later permission error or crash).
    for (const [i, file] of files.entries()) await rename(join(stage, String(i)), file.path);
  } finally {
    await rm(stage, { recursive: true, force: true });
  }
  return outDir;
}

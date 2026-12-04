import { rm } from "node:fs/promises";

import { build, context } from "esbuild";

const watch = process.argv.includes("--watch");

const shared = {
  bundle: true,
  platform: "node",
  format: "cjs",
  target: "node20",
  sourcemap: true,
  external: ["electron"],
  logLevel: "info",
};

const entryPoints = [
  { entryPoints: ["src/main/main.ts"], outfile: "dist/main/main.cjs" },
  { entryPoints: ["src/preload/preload.ts"], outfile: "dist/preload/preload.cjs" },
];

if (!watch) {
  await rm("dist", { recursive: true, force: true });
}

for (const entry of entryPoints) {
  if (watch) {
    const ctx = await context({ ...shared, ...entry });
    await ctx.watch();
  } else {
    await build({ ...shared, ...entry });
  }
}

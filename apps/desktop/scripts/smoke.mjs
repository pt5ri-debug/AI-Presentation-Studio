#!/usr/bin/env node
/**
 * Runs the Electron smoke checks against the bundled main process.
 *
 * `backend` mode only exercises the main <-> Python handshake and works on a
 * machine without a display. `full` mode also loads the renderer, so it needs a
 * desktop session (Windows/macOS) or `xvfb-run` on headless Linux.
 */
import { spawn } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const desktopDir = resolve(here, "..");
const repoRoot = resolve(desktopDir, "..", "..");

const mode = process.argv[2] === "full" ? "full" : "backend";
const extraArgs = process.argv.slice(3);

function run(command, args, options) {
  return new Promise((resolveRun, rejectRun) => {
    const child = spawn(command, args, { stdio: "inherit", ...options });
    child.on("error", rejectRun);
    child.on("exit", (code) => (code === 0 ? resolveRun() : rejectRun(new Error(`${command} exited with ${code}`))));
  });
}

function electronBinary() {
  const path = join(repoRoot, "node_modules", "electron", "path.txt");
  if (!existsSync(path)) {
    throw new Error(
      "The Electron binary is missing. Run `npm rebuild electron` (npm >= 12 blocks install scripts unless allowScripts lists the package).",
    );
  }
  const relative = readFileSync(path, "utf8").trim();
  const binary = join(repoRoot, "node_modules", "electron", "dist", relative);
  if (!existsSync(binary)) {
    throw new Error(`The Electron binary at ${binary} is missing. Run \`npm rebuild electron\`.`);
  }
  return binary;
}

async function main() {
  await run("node", [join(desktopDir, "scripts", "build.mjs")], { cwd: desktopDir });

  if (mode === "full" && process.platform === "linux" && !process.env.DISPLAY) {
    throw new Error(
      "No DISPLAY is set. Run `xvfb-run -a npm run smoke:desktop` or execute on Windows/macOS.",
    );
  }

  const args = [join(desktopDir, "dist", "main", "main.cjs"), ...extraArgs];
  if (mode === "backend" && process.platform === "linux" && !process.env.DISPLAY) {
    args.push("--ozone-platform=headless");
  }

  await run(electronBinary(), args, {
    cwd: repoRoot,
    env: { ...process.env, APS_SMOKE: mode },
  });
  console.log(`\n${mode} smoke checks passed.`);
}

main().catch((error) => {
  console.error(error instanceof Error ? error.message : String(error));
  process.exit(1);
});

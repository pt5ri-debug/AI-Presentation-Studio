#!/usr/bin/env node
/**
 * Cross-platform Python task runner so the root npm scripts work on Windows
 * (where the virtualenv lives in .venv/Scripts) and on POSIX hosts.
 */
import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const repoRoot = resolve(fileURLToPath(new URL("..", import.meta.url)));
const backendDir = join(repoRoot, "backend");
const isWindows = process.platform === "win32";

const venvPython = join(
  backendDir,
  ".venv",
  isWindows ? "Scripts" : "bin",
  isWindows ? "python.exe" : "python",
);
const systemPython = process.env.PYTHON ?? (isWindows ? "python.exe" : "python3");

function run(command, args, cwd = repoRoot) {
  return new Promise((resolveRun, rejectRun) => {
    const child = spawn(command, args, { cwd, stdio: "inherit" });
    child.on("error", rejectRun);
    child.on("exit", (code) => (code === 0 ? resolveRun() : rejectRun(new Error(`${command} exited with ${code}`))));
  });
}

async function ensureVenv() {
  if (!existsSync(venvPython)) {
    await run(systemPython, ["-m", "venv", join(backendDir, ".venv")]);
    // A fresh venv is empty; every task that needs it also needs the deps.
    await run(venvPython, [
      "-m",
      "pip",
      "install",
      "--disable-pip-version-check",
      "-q",
      "-r",
      join(backendDir, "requirements-dev.txt"),
    ]);
  }
  return venvPython;
}

const tasks = {
  async setup() {
    const python = await ensureVenv();
    await run(python, ["-m", "pip", "install", "--upgrade", "pip"]);
    await run(python, ["-m", "pip", "install", "-r", join(backendDir, "requirements-dev.txt")]);
  },
  async test() {
    await run(await ensureVenv(), withExtra(["-m", "pytest"]), backendDir);
  },
  async lint() {
    const python = await ensureVenv();
    await run(python, ["-m", "ruff", "check", "app", "tests"], backendDir);
    await run(python, ["-m", "ruff", "format", "--check", "app", "tests"], backendDir);
  },
  async format() {
    const python = await ensureVenv();
    await run(python, ["-m", "ruff", "format", "app", "tests"], backendDir);
    await run(python, ["-m", "ruff", "check", "--fix", "app", "tests"], backendDir);
  },
  async "export-schemas"() {
    await run(await ensureVenv(), [join(backendDir, "scripts", "export_schemas.py")]);
  },
};

const task = process.argv[2];
const extraArgs = process.argv.slice(3);
if (!task || !tasks[task]) {
  console.error(`Usage: node scripts/python.mjs <${Object.keys(tasks).join("|")}> [args...]`);
  process.exit(1);
}

const withExtra = (base) => [...base, ...extraArgs];

tasks[task]().catch((error) => {
  console.error(error instanceof Error ? error.message : String(error));
  process.exit(1);
});

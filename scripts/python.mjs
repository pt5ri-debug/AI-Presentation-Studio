#!/usr/bin/env node
/**
 * Cross-platform Python task runner so the root npm scripts work on Windows
 * (where the virtualenv lives in .venv/Scripts) and on POSIX hosts.
 */
import { spawn, spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { PYTHON_SUPPORTED, pythonVersionSupported } from "./dev-platform.mjs";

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

function assertSupportedPython(python) {
  const probe = spawnSync(
    python,
    ["-c", "import sys; sys.stdout.write('%d.%d' % sys.version_info[:2])"],
    { encoding: "utf8" },
  );
  const version = probe.status === 0 ? (probe.stdout ?? "").trim() : "";
  if (version && !pythonVersionSupported(version)) {
    console.error(
      `[python] ${python} is Python ${version}; this project supports ${PYTHON_SUPPORTED}.\n` +
        "Install Python 3.13, delete backend/.venv, then run `npm run backend:install` again.",
    );
    process.exit(1);
  }
}

async function verifyDependencies(python) {
  const probe = spawnSync(python, ["-c", "import pydantic_core"], { encoding: "utf8" });
  if (probe.status !== 0) {
    console.error(
      `[python] ${python} cannot import the backend dependencies: ` +
        `${(probe.stderr ?? "").trim().split("\n").pop()}\n` +
        "Delete backend/.venv and run `npm run backend:install` again.",
    );
    process.exit(1);
  }
}

async function ensureVenv() {
  if (!existsSync(venvPython)) {
    assertSupportedPython(systemPython);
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
    await verifyDependencies(venvPython);
  }
  assertSupportedPython(venvPython);
  return venvPython;
}

const tasks = {
  async setup() {
    const python = await ensureVenv();
    await run(python, ["-m", "pip", "install", "--upgrade", "pip"]);
    await run(python, ["-m", "pip", "install", "-r", join(backendDir, "requirements-dev.txt")]);
    await verifyDependencies(python);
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

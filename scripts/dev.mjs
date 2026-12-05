#!/usr/bin/env node
/**
 * Development orchestrator: starts the FastAPI backend on a free loopback port,
 * waits until it is healthy, then launches the Vite dev server and Electron with
 * the backend URL and application token wired through the environment.
 *
 * Run it from the repository root: `npm run dev`.
 */
import { spawn, spawnSync } from "node:child_process";
import { createServer } from "node:net";
import { existsSync, readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import {
  PYTHON_SUPPORTED,
  electronBinary,
  killTree,
  npmInvocation,
  pythonPath,
  pythonVersionSupported,
} from "./dev-platform.mjs";

const require = createRequire(import.meta.url);

const repoRoot = resolve(fileURLToPath(new URL("..", import.meta.url)));
const backendDir = join(repoRoot, "backend");
const dataDir = join(repoRoot, ".dev-data");
const PREFERRED_RENDERER_PORT = Number(process.env.APS_RENDERER_PORT ?? 5173);

const children = new Set();
let shuttingDown = false;

function log(message) {
  console.log(`[dev] ${message}`);
}

function probe(python, code) {
  const result = spawnSync(python, ["-c", code], { encoding: "utf8" });
  return {
    ok: result.status === 0,
    stdout: (result.stdout ?? "").trim(),
    stderr: (result.stderr ?? "").trim(),
  };
}

/** A stale or mismatched virtualenv fails deep inside pydantic; catch it here. */
function checkBackendPython(python) {
  const version = probe(python, "import sys; sys.stdout.write('%d.%d' % sys.version_info[:2])");
  if (!version.ok) {
    throw new Error(`Backend interpreter ${python} could not be started.`);
  }
  if (!pythonVersionSupported(version.stdout)) {
    throw new Error(
      `Backend interpreter is Python ${version.stdout}; this project supports Python ${PYTHON_SUPPORTED}.\n` +
        "Install Python 3.13, delete backend/.venv, then run `npm run backend:install`.",
    );
  }
  const deps = probe(python, "import pydantic_core");
  if (!deps.ok) {
    throw new Error(
      `Backend dependencies are not importable with ${python}: ${deps.stderr.split("\n").pop()}\n` +
        "Delete backend/.venv and run `npm run backend:install` again.",
    );
  }
}

function freePort() {
  return new Promise((resolvePort, reject) => {
    const server = createServer();
    server.unref();
    server.on("error", reject);
    server.listen(0, "127.0.0.1", () => {
      const { port } = server.address();
      server.close(() => resolvePort(port));
    });
  });
}

function isPortFree(port) {
  return new Promise((resolvePort) => {
    const server = createServer();
    server.unref();
    server.once("error", () => resolvePort(false));
    server.listen(port, "127.0.0.1", () => server.close(() => resolvePort(true)));
  });
}

/** Prefer the documented port, but do not fail when another dev server owns it. */
async function findRendererPort() {
  if (process.env.APS_RENDERER_PORT) {
    return PREFERRED_RENDERER_PORT;
  }
  for (let port = PREFERRED_RENDERER_PORT; port < PREFERRED_RENDERER_PORT + 20; port += 1) {
    if (await isPortFree(port)) {
      return port;
    }
  }
  return freePort();
}

async function waitForUrl(url, { label = url, timeoutMs = 60_000 } = {}) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    try {
      const response = await fetch(url, { signal: AbortSignal.timeout(1_500) });
      if (response.ok) {
        return;
      }
    } catch {
      // Still starting.
    }
    await new Promise((done) => setTimeout(done, 250));
  }
  throw new Error(`${label} did not become reachable at ${url}`);
}

function readToken(path, timeoutMs = 10_000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    if (existsSync(path)) {
      const token = readFileSync(path, "utf8").trim();
      if (token) {
        return token;
      }
    }
    Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 100);
  }
  throw new Error(`Timed out waiting for ${path}`);
}

function track(child) {
  children.add(child);
  child.on("exit", () => children.delete(child));
  return child;
}

function launch(name, command, args, options = {}) {
  const child = track(spawn(command, args, { stdio: "inherit", ...options }));
  child.on("error", (error) => {
    log(`${name} could not start: ${error.message}`);
    void shutdown(1);
  });
  child.on("exit", (code) => {
    if (!shuttingDown && name !== "electron") {
      log(`${name} exited with code ${code}; shutting down.`);
      void shutdown(code ?? 1);
    }
  });
  return child;
}

/** Runs a build step to completion; a non-zero exit aborts the orchestration. */
function runOnce(name, command, args, options = {}) {
  return new Promise((resolveRun, reject) => {
    const child = track(spawn(command, args, { stdio: "inherit", ...options }));
    child.on("error", (error) => reject(new Error(`${name} could not start: ${error.message}`)));
    child.on("exit", (code) => {
      if (code === 0) {
        resolveRun();
      } else {
        reject(new Error(`${name} exited with code ${code}`));
      }
    });
  });
}

async function shutdown(code = 0) {
  if (shuttingDown) {
    return;
  }
  shuttingDown = true;
  for (const child of children) {
    killTree(child, { spawn });
  }
  setTimeout(() => process.exit(code), 500);
}

async function main() {
  if (resolve(process.cwd()) !== repoRoot) {
    log(`note: start from the repository root (${repoRoot})`);
  }

  const port = await freePort();
  const rendererPort = await findRendererPort();
  const healthUrl = `http://127.0.0.1:${port}/health/live`;
  const apiBaseUrl = `http://127.0.0.1:${port}`;

  const python = pythonPath(backendDir);
  checkBackendPython(python);

  log(`starting backend on ${apiBaseUrl} (data: ${dataDir})`);
  launch("backend", python, ["run.py"], {
    cwd: backendDir,
    env: {
      ...process.env,
      APS_HOST: "127.0.0.1",
      APS_PORT: String(port),
      APS_DATA_DIR: dataDir,
      APS_ENVIRONMENT: "development",
      APS_CORS_ORIGINS: JSON.stringify([
        `http://127.0.0.1:${rendererPort}`,
        `http://localhost:${rendererPort}`,
      ]),
      PYTHONUNBUFFERED: "1",
    },
  });

  await waitForUrl(healthUrl, { label: "backend" });
  const token = readToken(join(dataDir, "app_token"));
  log("backend healthy; starting renderer and desktop shell");

  if (rendererPort !== PREFERRED_RENDERER_PORT) {
    log(`renderer port ${PREFERRED_RENDERER_PORT} is busy; using ${rendererPort}`);
  }
  const rendererUrl = `http://127.0.0.1:${rendererPort}`;
  const renderer = npmInvocation([
    "run",
    "dev",
    "-w",
    "@aps/renderer",
    "--",
    "--port",
    String(rendererPort),
    "--strictPort",
    "--host",
    "127.0.0.1",
  ]);
  launch("renderer", renderer.command, renderer.args, {
    cwd: repoRoot,
    shell: renderer.shell,
    env: { ...process.env, VITE_API_BASE_URL: apiBaseUrl, VITE_APP_TOKEN: token },
  });

  const build = npmInvocation(["run", "build", "-w", "@aps/desktop"]);
  await runOnce("desktop build", build.command, build.args, {
    cwd: repoRoot,
    shell: build.shell,
  });

  await waitForUrl(rendererUrl, { label: "renderer" });

  // Extra arguments are forwarded to Electron, e.g. `npm run dev -- --no-sandbox`.
  const electronArgs = [
    join("apps", "desktop", "dist", "main", "main.cjs"),
    ...process.argv.slice(2),
  ];
  launch(
    "electron",
    electronBinary(repoRoot, { loadPackage: () => require("electron") }),
    electronArgs,
    {
      cwd: repoRoot,
      env: {
        ...process.env,
        APS_RENDERER_URL: rendererUrl,
        // Reuse the backend above instead of spawning a second one.
        APS_API_BASE_URL: apiBaseUrl,
        APS_APP_TOKEN: token,
      },
    },
  );

  process.on("SIGINT", () => void shutdown(0));
  process.on("SIGTERM", () => void shutdown(0));
}

main().catch((error) => {
  console.error(`[dev] ${error instanceof Error ? error.message : String(error)}`);
  void shutdown(1);
});

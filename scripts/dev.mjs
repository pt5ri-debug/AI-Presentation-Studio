#!/usr/bin/env node
/**
 * Development orchestrator: starts the FastAPI backend on a free loopback port,
 * waits until it is healthy, then launches the Vite dev server and Electron with
 * the backend URL and application token wired through the environment.
 */
import { spawn } from "node:child_process";
import { createServer } from "node:net";
import { existsSync, readFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const repoRoot = resolve(fileURLToPath(new URL("..", import.meta.url)));
const backendDir = join(repoRoot, "backend");
const dataDir = join(repoRoot, ".dev-data");
const RENDERER_PORT = Number(process.env.APS_RENDERER_PORT ?? 5173);

const children = new Set();
let shuttingDown = false;

function log(message) {
  console.log(`[dev] ${message}`);
}

function pythonPath() {
  const venv =
    process.platform === "win32"
      ? join(backendDir, ".venv", "Scripts", "python.exe")
      : join(backendDir, ".venv", "bin", "python");
  if (existsSync(venv)) {
    return venv;
  }
  return process.platform === "win32" ? "python.exe" : "python3";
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

async function waitForHealth(url, timeoutMs = 30_000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    try {
      const response = await fetch(url, { signal: AbortSignal.timeout(1_500) });
      if (response.ok) {
        return;
      }
    } catch {
      // Backend is still starting.
    }
    await new Promise((done) => setTimeout(done, 250));
  }
  throw new Error(`Backend did not become healthy at ${url}`);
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

function launch(name, command, args, options = {}) {
  const child = spawn(command, args, { stdio: "inherit", ...options });
  children.add(child);
  child.on("exit", (code) => {
    children.delete(child);
    if (!shuttingDown && name !== "electron") {
      log(`${name} exited with code ${code}; shutting down.`);
      void shutdown(code ?? 1);
    }
  });
  return child;
}

async function shutdown(code = 0) {
  if (shuttingDown) {
    return;
  }
  shuttingDown = true;
  for (const child of children) {
    child.kill("SIGTERM");
  }
  setTimeout(() => process.exit(code), 500);
}

async function main() {
  const port = await freePort();
  const healthUrl = `http://127.0.0.1:${port}/health/live`;
  const apiBaseUrl = `http://127.0.0.1:${port}`;

  log(`starting backend on ${apiBaseUrl} (data: ${dataDir})`);
  launch("backend", pythonPath(), ["run.py"], {
    cwd: backendDir,
    env: {
      ...process.env,
      APS_HOST: "127.0.0.1",
      APS_PORT: String(port),
      APS_DATA_DIR: dataDir,
      APS_ENVIRONMENT: "development",
      APS_CORS_ORIGINS: JSON.stringify([
        `http://127.0.0.1:${RENDERER_PORT}`,
        `http://localhost:${RENDERER_PORT}`,
      ]),
      PYTHONUNBUFFERED: "1",
    },
  });

  await waitForHealth(healthUrl);
  const token = readToken(join(dataDir, "app_token"));
  log("backend healthy; starting renderer and desktop shell");

  const rendererUrl = `http://127.0.0.1:${RENDERER_PORT}`;
  launch("renderer", "npm", ["run", "dev", "-w", "@aps/renderer", "--", "--port", String(RENDERER_PORT)], {
    cwd: repoRoot,
    env: { ...process.env, VITE_API_BASE_URL: apiBaseUrl, VITE_APP_TOKEN: token },
  });

  launch("desktop-build", "npm", ["run", "build", "-w", "@aps/desktop"], { cwd: repoRoot });

  await new Promise((done) => setTimeout(done, 1_500));

  launch("electron", "npx", ["electron", join("apps", "desktop", "dist", "main", "main.cjs")], {
    cwd: repoRoot,
    env: {
      ...process.env,
      APS_RENDERER_URL: rendererUrl,
      // Reuse the backend above instead of spawning a second one.
      APS_API_BASE_URL: apiBaseUrl,
      APS_APP_TOKEN: token,
    },
  });

  process.on("SIGINT", () => void shutdown(0));
  process.on("SIGTERM", () => void shutdown(0));
}

main().catch((error) => {
  console.error(`[dev] ${error instanceof Error ? error.message : String(error)}`);
  void shutdown(1);
});

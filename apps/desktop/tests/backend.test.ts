import { createServer } from "node:http";
import type { AddressInfo } from "node:net";
import { mkdtemp, mkdir, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { afterAll, describe, expect, it } from "vitest";

import {
  ManagedBackend,
  buildBackendCommand,
  resolvePythonExecutable,
  waitForHealth,
} from "../src/main/backend";
import { findFreePort } from "../src/main/security";

const scratchDirs: string[] = [];

async function scratch(): Promise<string> {
  const dir = await mkdtemp(join(tmpdir(), "aps-backend-"));
  scratchDirs.push(dir);
  return dir;
}

afterAll(async () => {
  await Promise.all(scratchDirs.map((dir) => rm(dir, { recursive: true, force: true })));
});

describe("python executable resolution", () => {
  it("prefers an explicit interpreter", () => {
    expect(resolvePythonExecutable("/app/backend", "linux", "/usr/bin/python3.13")).toBe(
      "/usr/bin/python3.13",
    );
  });

  it("uses the project virtualenv when it exists", async () => {
    const backendDir = await scratch();
    const venvBin = join(backendDir, ".venv", "bin");
    await mkdir(venvBin, { recursive: true });
    await writeFile(join(venvBin, "python"), "", "utf8");

    expect(resolvePythonExecutable(backendDir, "linux")).toBe(join(venvBin, "python"));
  });

  it("falls back to PATH interpreters", async () => {
    const backendDir = await scratch();
    expect(resolvePythonExecutable(backendDir, "win32")).toBe("python.exe");
    expect(resolvePythonExecutable(backendDir, "linux")).toBe("python3");
  });
});

describe("backend command", () => {
  it("passes the local port, data directory and environment", async () => {
    const backendDir = await scratch();
    const command = buildBackendCommand({
      backendDir,
      port: 8756,
      dataDir: "/tmp/aps-data",
      environment: "test",
      pythonPath: "/usr/bin/python3",
    });

    expect(command.command).toBe("/usr/bin/python3");
    expect(command.args).toEqual(["run.py"]);
    expect(command.cwd).toBe(backendDir);
    expect(command.env).toMatchObject({
      APS_HOST: "127.0.0.1",
      APS_PORT: "8756",
      APS_DATA_DIR: "/tmp/aps-data",
      APS_ENVIRONMENT: "test",
      APS_PARENT_PID: String(process.pid),
      PYTHONUNBUFFERED: "1",
    });
    expect(command.env.APS_CORS_ORIGINS).toBeUndefined();
  });

  it("allows the renderer origin so the packaged window can call the API", async () => {
    const backendDir = await scratch();
    const command = buildBackendCommand({
      backendDir,
      port: 8756,
      dataDir: "/tmp/aps-data",
      environment: "production",
      corsOrigins: ["null"],
    });

    expect(command.env.APS_CORS_ORIGINS).toBe('["null"]');
  });
});

describe("waitForHealth", () => {
  it("resolves as soon as the endpoint is healthy", async () => {
    const server = createServer((_request, response) => {
      response.writeHead(200, { "content-type": "application/json" });
      response.end('{"status":"ok"}');
    });
    await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
    const { port } = server.address() as AddressInfo;

    try {
      await expect(
        waitForHealth(`http://127.0.0.1:${port}/health/live`, { timeoutMs: 2_000 }),
      ).resolves.toBeUndefined();
    } finally {
      server.closeAllConnections();
      await new Promise<void>((resolve) => server.close(() => resolve()));
    }
  });

  it("fails when the endpoint never becomes healthy", async () => {
    const server = createServer((_request, response) => {
      response.writeHead(503);
      response.end();
    });
    await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
    const { port } = server.address() as AddressInfo;

    try {
      await expect(
        waitForHealth(`http://127.0.0.1:${port}/health/live`, {
          timeoutMs: 400,
          intervalMs: 50,
        }),
      ).rejects.toThrow(/did not become healthy/);
    } finally {
      server.closeAllConnections();
      await new Promise<void>((resolve) => server.close(() => resolve()));
    }
  });
});

describe("ManagedBackend", () => {
  it("starts a real child process, waits for health and stops it", async () => {
    const port = await findFreePort();
    const script = `
      const http = require("node:http");
      const server = http.createServer((request, response) => {
        if (request.url === "/health/live") {
          response.writeHead(200, { "content-type": "application/json" });
          response.end('{"status":"ok"}');
          return;
        }
        response.writeHead(404);
        response.end();
      });
      server.listen(${port}, "127.0.0.1");
      process.on("SIGTERM", () => server.close(() => process.exit(0)));
    `;

    const managed = new ManagedBackend(
      {
        command: process.execPath,
        args: ["-e", script],
        cwd: process.cwd(),
        env: process.env,
      },
      { healthUrl: `http://127.0.0.1:${port}/health/live`, timeoutMs: 8_000, stopTimeoutMs: 3_000 },
    );

    await managed.start();
    expect(managed.running).toBe(true);
    await expect(fetch(`http://127.0.0.1:${port}/health/live`)).resolves.toMatchObject({
      status: 200,
    });

    await managed.stop();
    expect(managed.running).toBe(false);
    await expect(fetch(`http://127.0.0.1:${port}/health/live`)).rejects.toThrow();
  });

  it("surfaces a missing interpreter instead of crashing the main process", async () => {
    const port = await findFreePort();
    const managed = new ManagedBackend(
      {
        command: "aps-python-that-does-not-exist",
        args: ["run.py"],
        cwd: process.cwd(),
        env: process.env,
      },
      { healthUrl: `http://127.0.0.1:${port}/health/live`, timeoutMs: 500, stopTimeoutMs: 300 },
    );

    await expect(managed.start()).rejects.toThrow(/Unable to launch the local backend/);
    expect(managed.lastExitReason).toContain("failed to start");
  });

  it("reports a crash instead of hanging", async () => {
    const port = await findFreePort();
    const managed = new ManagedBackend(
      {
        command: process.execPath,
        args: ["-e", "process.exit(3)"],
        cwd: process.cwd(),
        env: process.env,
      },
      { healthUrl: `http://127.0.0.1:${port}/health/live`, timeoutMs: 600, stopTimeoutMs: 500 },
    );

    await expect(managed.start()).rejects.toThrow(/did not become healthy/);
    expect(managed.running).toBe(false);
    expect(managed.lastExitReason).toContain("code 3");
  });
});

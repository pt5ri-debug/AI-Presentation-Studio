import { createServer, type Server } from "node:http";
import type { AddressInfo } from "node:net";

import { afterAll, describe, expect, it } from "vitest";

import { probeBackend, summarize, type SmokeCheck } from "../src/main/smoke";

const servers: Server[] = [];

afterAll(async () => {
  await Promise.all(
    servers.map(
      (server) =>
        new Promise<void>((resolve) => {
          server.closeAllConnections();
          server.close(() => resolve());
        }),
    ),
  );
});

async function fakeApi(options: {
  healthStatus: number;
  tokenRequired: boolean;
}): Promise<string> {
  const server = createServer((request, response) => {
    const authorized = request.headers["x-app-token"] === "test-token";
    if (request.url === "/health") {
      response.writeHead(options.healthStatus, { "content-type": "application/json" });
      response.end(JSON.stringify({ status: "ready", database: true }));
      return;
    }
    if (request.url === "/api/v1/projects") {
      const status = options.tokenRequired && !authorized ? 401 : 200;
      response.writeHead(status, { "content-type": "application/json" });
      response.end(JSON.stringify({ items: [], total: 0 }));
      return;
    }
    response.writeHead(404);
    response.end();
  });
  servers.push(server);
  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
  const { port } = server.address() as AddressInfo;
  return `http://127.0.0.1:${port}`;
}

const payload = (apiBaseUrl: string) => ({
  apiBaseUrl,
  appToken: "test-token",
  platform: "linux",
  appVersion: "0.1.0",
});

describe("smoke probes", () => {
  it("passes when the backend is healthy and enforces the token", async () => {
    const apiBaseUrl = await fakeApi({ healthStatus: 200, tokenRequired: true });
    const checks = await probeBackend(payload(apiBaseUrl));

    expect(checks.map((check) => check.ok)).toEqual([true, true, true]);
  });

  it("fails when the API answers without a token", async () => {
    const apiBaseUrl = await fakeApi({ healthStatus: 200, tokenRequired: false });
    const checks = await probeBackend(payload(apiBaseUrl));

    expect(checks.find((check) => check.name.includes("rejects"))?.ok).toBe(false);
  });

  it("fails when the backend is not ready", async () => {
    const apiBaseUrl = await fakeApi({ healthStatus: 503, tokenRequired: true });
    const checks = await probeBackend(payload(apiBaseUrl));

    expect(checks[0]?.ok).toBe(false);
  });

  it("fails when nothing is listening", async () => {
    const checks = await probeBackend(payload("http://127.0.0.1:1"));
    expect(checks.every((check) => !check.ok)).toBe(true);
  });

  it("summarises only green reports as ok", () => {
    const green: SmokeCheck[] = [{ name: "a", ok: true }];
    const red: SmokeCheck[] = [{ name: "a", ok: false }];

    expect(summarize("backend", green)).toMatchObject({ mode: "backend", ok: true });
    expect(summarize("full", red)).toMatchObject({ mode: "full", ok: false });
  });
});

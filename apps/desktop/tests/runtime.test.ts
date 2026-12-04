import { mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

import { afterAll, describe, expect, it } from "vitest";

import {
  buildRuntimePayload,
  isTrustedSender,
  readInjectedBackend,
  waitForFileContents,
} from "../src/main/runtime";
import { createNavigationPolicy } from "../src/main/security";
import { assertNoArguments } from "../src/shared/ipc";

const scratchDirs: string[] = [];

async function scratch(): Promise<string> {
  const dir = await mkdtemp(join(tmpdir(), "aps-runtime-"));
  scratchDirs.push(dir);
  return dir;
}

afterAll(async () => {
  await Promise.all(scratchDirs.map((dir) => rm(dir, { recursive: true, force: true })));
});

describe("runtime helpers", () => {
  it("waits for a token file to appear", async () => {
    const dir = await scratch();
    const tokenPath = join(dir, "app_token");
    setTimeout(() => {
      void writeFile(tokenPath, "abc123\n", "utf8");
    }, 100);

    await expect(
      waitForFileContents(tokenPath, { timeoutMs: 2_000, intervalMs: 20 }),
    ).resolves.toBe("abc123");
  });

  it("ignores empty token files until the deadline", async () => {
    const dir = await scratch();
    const tokenPath = join(dir, "app_token");
    await writeFile(tokenPath, "   \n", "utf8");

    await expect(
      waitForFileContents(tokenPath, { timeoutMs: 150, intervalMs: 20 }),
    ).rejects.toThrow(/Timed out waiting/);
  });

  it("builds the renderer runtime payload", () => {
    const payload = buildRuntimePayload({
      port: 8756,
      token: "secret",
      appVersion: "0.1.0",
      platform: "win32",
    });
    expect(payload).toEqual({
      apiBaseUrl: "http://127.0.0.1:8756",
      appToken: "secret",
      platform: "win32",
      appVersion: "0.1.0",
    });
  });

  it("accepts only trusted IPC senders", async () => {
    const dir = await scratch();
    const rendererFile = join(dir, "index.html");
    const policy = createNavigationPolicy({
      rendererFile,
      devServerUrl: "http://127.0.0.1:5173",
    });

    expect(isTrustedSender(pathToFileURL(rendererFile).href, policy)).toBe(true);
    expect(isTrustedSender("http://127.0.0.1:5173/", policy)).toBe(true);
    expect(isTrustedSender("file:///etc/passwd", policy)).toBe(false);
    expect(isTrustedSender("https://evil.example.com/", policy)).toBe(false);
    expect(isTrustedSender(undefined, policy)).toBe(false);
  });

  it("reuses an injected dev backend and ignores anything not on loopback", () => {
    expect(
      readInjectedBackend({ APS_API_BASE_URL: "http://127.0.0.1:8756", APS_APP_TOKEN: "t" }),
    ).toEqual({ apiBaseUrl: "http://127.0.0.1:8756", token: "t" });
    expect(readInjectedBackend({ APS_API_BASE_URL: "http://127.0.0.1:8756" })).toBeNull();
    expect(
      readInjectedBackend({ APS_API_BASE_URL: "https://evil.example.com", APS_APP_TOKEN: "t" }),
    ).toBeNull();
    expect(
      readInjectedBackend({ APS_API_BASE_URL: "http://192.168.1.10:8756", APS_APP_TOKEN: "t" }),
    ).toBeNull();
    expect(readInjectedBackend({})).toBeNull();
  });

  it("rejects IPC arguments", () => {
    expect(() => assertNoArguments([])).not.toThrow();
    expect(() => assertNoArguments(["extra"])).toThrow(/does not accept arguments/);
  });
});

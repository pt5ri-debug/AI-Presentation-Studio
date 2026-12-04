import { existsSync, readFileSync } from "node:fs";

import type { RuntimeConfigPayload } from "../shared/ipc";

export interface FileWaitOptions {
  timeoutMs?: number;
  intervalMs?: number;
}

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

/** Wait for the backend to create its token file, then return the contents. */
export async function waitForFileContents(
  path: string,
  { timeoutMs = 10_000, intervalMs = 100 }: FileWaitOptions = {},
): Promise<string> {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    if (existsSync(path)) {
      const contents = readFileSync(path, "utf8").trim();
      if (contents) {
        return contents;
      }
    }
    await sleep(intervalMs);
  }
  throw new Error(`Timed out waiting for ${path}`);
}

export function buildRuntimePayload(input: {
  port: number;
  token: string;
  appVersion: string;
  platform?: string;
}): RuntimeConfigPayload {
  return {
    apiBaseUrl: `http://127.0.0.1:${input.port}`,
    appToken: input.token,
    platform: input.platform ?? process.platform,
    appVersion: input.appVersion,
  };
}

/** Only the bundled renderer may read runtime configuration. */
export function isTrustedSender(frameUrl: string | undefined, origins: string[]): boolean {
  if (!frameUrl) {
    return false;
  }
  try {
    const url = new URL(frameUrl);
    if (url.protocol === "file:") {
      return origins.includes("file://");
    }
    return origins.includes(url.origin);
  } catch {
    return false;
  }
}

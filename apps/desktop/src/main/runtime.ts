import { existsSync, readFileSync } from "node:fs";

import type { RuntimeConfigPayload } from "../shared/ipc";
import { isAllowedNavigation, type NavigationPolicy } from "./security";

export interface InjectedBackend {
  apiBaseUrl: string;
  token: string;
}

/**
 * `scripts/dev.mjs` starts the backend itself and hands the shell its address,
 * so the main process must not spawn a second one.
 */
export function readInjectedBackend(
  env: NodeJS.ProcessEnv = process.env,
): InjectedBackend | null {
  const apiBaseUrl = env.APS_API_BASE_URL;
  const token = env.APS_APP_TOKEN;
  if (!apiBaseUrl || !token) {
    return null;
  }
  try {
    const url = new URL(apiBaseUrl);
    const isLoopback = url.hostname === "127.0.0.1" || url.hostname === "localhost";
    if (url.protocol !== "http:" || !isLoopback) {
      return null;
    }
  } catch {
    return null;
  }
  return { apiBaseUrl, token };
}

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

/** Only the bundled renderer (or the dev server) may read runtime configuration. */
export function isTrustedSender(frameUrl: string | undefined, policy: NavigationPolicy): boolean {
  if (!frameUrl) {
    return false;
  }
  return isAllowedNavigation(frameUrl, policy);
}

import type { WebContents } from "electron";

import type { RuntimeConfigPayload } from "../shared/ipc";

/**
 * Phase 0 smoke checks. `backend` mode exercises the main-process handshake with
 * the Python backend and needs no display; `full` mode additionally loads the
 * bundled renderer and asserts the preload bridge and CSP-protected API calls.
 */
export type SmokeMode = "backend" | "full";

export interface SmokeCheck {
  name: string;
  ok: boolean;
  detail?: string;
}

export interface SmokeReport {
  mode: SmokeMode;
  ok: boolean;
  checks: SmokeCheck[];
}

export function summarize(mode: SmokeMode, checks: SmokeCheck[]): SmokeReport {
  return { mode, ok: checks.every((check) => check.ok), checks };
}

async function status(url: string, token?: string): Promise<number> {
  const headers: Record<string, string> = token ? { "x-app-token": token } : {};
  const response = await fetch(url, { headers, signal: AbortSignal.timeout(5_000) });
  return response.status;
}

export async function probeBackend(payload: RuntimeConfigPayload): Promise<SmokeCheck[]> {
  const checks: SmokeCheck[] = [];
  try {
    const response = await fetch(`${payload.apiBaseUrl}/health`, {
      signal: AbortSignal.timeout(5_000),
    });
    const body = (await response.json()) as { status?: string; database?: boolean };
    checks.push({
      name: "backend health is ready",
      ok: response.status === 200 && body.status === "ready" && body.database === true,
      detail: `${response.status} ${JSON.stringify(body)}`,
    });
  } catch (error) {
    checks.push({ name: "backend health is ready", ok: false, detail: String(error) });
  }

  const unauthorized = await status(`${payload.apiBaseUrl}/api/v1/projects`).catch(() => 0);
  checks.push({
    name: "API rejects requests without the token",
    ok: unauthorized === 401,
    detail: `status ${unauthorized}`,
  });

  const authorized = await status(
    `${payload.apiBaseUrl}/api/v1/projects`,
    payload.appToken,
  ).catch(() => 0);
  checks.push({
    name: "API accepts requests with the token",
    ok: authorized === 200,
    detail: `status ${authorized}`,
  });

  return checks;
}

interface CallResult {
  status: number;
  error: string | null;
}

interface RendererProbe {
  bridge: boolean;
  title: string;
  dir: string;
  heading: string;
  health: CallResult;
  unauthorized: CallResult;
  authorized: CallResult;
}

const RENDERER_SCRIPT = `(async () => {
  const config = await window.aps.getRuntimeConfig();
  const waitForHeading = async (timeoutMs) => {
    const deadline = Date.now() + timeoutMs;
    while (Date.now() < deadline) {
      const heading = document.querySelector("h1");
      if (heading && heading.textContent.trim()) return heading.textContent;
      await new Promise((resolve) => setTimeout(resolve, 100));
    }
    return document.querySelector("h1")?.textContent ?? "";
  };
  const call = async (path, withToken) => {
    const headers = withToken ? { "x-app-token": config.appToken } : {};
    try {
      const response = await fetch(config.apiBaseUrl + path, { headers });
      return { status: response.status, error: null };
    } catch (error) {
      return { status: 0, error: String(error) };
    }
  };
  return {
    bridge:
      typeof window.aps.getRuntimeConfig === "function" &&
      typeof window.aps.chooseProjectDirectory === "function" &&
      typeof window.aps.chooseModelsDirectory === "function",
    title: document.title,
    dir: document.documentElement.dir,
    heading: await waitForHeading(5000),
    health: await call("/health", true),
    unauthorized: await call("/api/v1/projects", false),
    authorized: await call("/api/v1/projects", true),
  };
})()`;

const describe = (result: CallResult) =>
  result.error ? `error: ${result.error}` : `status ${result.status}`;

export async function probeRenderer(contents: WebContents): Promise<SmokeCheck[]> {
  const probe = (await contents.executeJavaScript(RENDERER_SCRIPT, true)) as RendererProbe;
  return [
    { name: "preload bridge is exposed", ok: probe.bridge === true },
    { name: "renderer mounted the app shell", ok: probe.heading.trim().length > 0, detail: probe.heading },
    { name: "document has a text direction", ok: probe.dir === "ltr" || probe.dir === "rtl", detail: probe.dir },
    { name: "renderer reaches the backend", ok: probe.health.status === 200, detail: describe(probe.health) },
    {
      name: "renderer is rejected without the token",
      ok: probe.unauthorized.status === 401,
      detail: describe(probe.unauthorized),
    },
    {
      name: "renderer is authorised with the token",
      ok: probe.authorized.status === 200,
      detail: describe(probe.authorized),
    },
  ];
}

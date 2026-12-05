import { app, BrowserWindow, dialog, ipcMain, session } from "electron";
import { join, resolve } from "node:path";

import { IPC_CHANNELS, assertNoArguments, type RuntimeConfigPayload } from "../shared/ipc";
import { ManagedBackend, buildBackendCommand } from "./backend";
import { chooseDirectory } from "./dialogs";
import {
  buildRuntimePayload,
  isTrustedSender,
  readInjectedBackend,
  waitForFileContents,
} from "./runtime";
import { createNavigationPolicy, findFreePort, type NavigationPolicy } from "./security";
import { probeBackend, probeRenderer, summarize, type SmokeMode } from "./smoke";
import {
  buildWindowOptions,
  installPermissionHandlers,
  installWebContentsGuards,
} from "./window";

const DEV_SERVER_URL = process.env.APS_RENDERER_URL;
const SMOKE_MODE = process.env.APS_SMOKE as SmokeMode | undefined;
const PRODUCTION_CSP = [
  "default-src 'self'",
  "script-src 'self'",
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data:",
  "font-src 'self' data:",
  "connect-src 'self' http://127.0.0.1:*",
  "object-src 'none'",
  "base-uri 'none'",
  "form-action 'none'",
  "frame-ancestors 'none'",
].join("; ");

interface ResourcePaths {
  backendDir: string;
  rendererFile: string;
  preloadPath: string;
}

let backend: ManagedBackend | null = null;
let mainWindow: BrowserWindow | null = null;
let resources: ResourcePaths | null = null;
let policy: NavigationPolicy | null = null;
let quitting = false;

function resolveResources(): ResourcePaths {
  if (app.isPackaged) {
    return {
      backendDir: join(process.resourcesPath, "backend"),
      rendererFile: join(process.resourcesPath, "renderer", "index.html"),
      preloadPath: join(__dirname, "..", "preload", "preload.cjs"),
    };
  }
  const repoRoot = resolve(__dirname, "..", "..", "..", "..");
  return {
    backendDir: join(repoRoot, "backend"),
    rendererFile: join(repoRoot, "apps", "renderer", "dist", "index.html"),
    preloadPath: join(__dirname, "..", "preload", "preload.cjs"),
  };
}

function applyContentSecurityPolicy(): void {
  session.defaultSession.webRequest.onHeadersReceived((details, callback) => {
    callback({
      responseHeaders: {
        ...details.responseHeaders,
        "Content-Security-Policy": [PRODUCTION_CSP],
      },
    });
  });
}

function createMainWindow(
  resources: ResourcePaths,
  policy: NavigationPolicy,
): { window: BrowserWindow; loaded: Promise<void> } {
  const window = new BrowserWindow(
    buildWindowOptions({
      preloadPath: resources.preloadPath,
      devServerUrl: DEV_SERVER_URL,
      rendererFile: resources.rendererFile,
      policy,
    }),
  );

  window.once("ready-to-show", () => window.show());

  const loaded = DEV_SERVER_URL
    ? window.loadURL(DEV_SERVER_URL)
    : window.loadFile(resources.rendererFile);

  return { window, loaded: loaded.then(() => undefined) };
}

async function shutdown(code: number): Promise<void> {
  try {
    await backend?.stop();
  } catch (error) {
    console.error("failed to stop the backend", error);
  }
  app.exit(code);
}

async function runSmoke(
  mode: SmokeMode,
  payload: RuntimeConfigPayload,
  resources: ResourcePaths,
  policy: NavigationPolicy,
): Promise<void> {
  const timer = setTimeout(() => {
    console.error("smoke run timed out");
    void shutdown(1);
  }, 90_000);
  timer.unref?.();

  const checks = await probeBackend(payload);
  if (mode === "full") {
    const { window, loaded } = createMainWindow(resources, policy);
    try {
      await loaded;
      checks.push(...(await probeRenderer(window.webContents)));
    } catch (error) {
      checks.push({ name: "renderer loaded", ok: false, detail: String(error) });
    }
  }

  clearTimeout(timer);
  const report = summarize(mode, checks);
  process.stdout.write(`${JSON.stringify(report, null, 2)}\n`);
  for (const check of report.checks.filter((entry) => !entry.ok)) {
    const detail = (check.detail ?? "").replace(/\s+/g, " ").trim();
    process.stdout.write(`::error title=smoke ${mode}::${check.name} — ${detail}\n`);
  }
  await shutdown(report.ok ? 0 : 1);
}

async function bootstrap(): Promise<void> {
  resources = resolveResources();
  const dataDir = process.env.APS_DATA_DIR ?? join(app.getPath("userData"), "data");
  policy = createNavigationPolicy({
    devServerUrl: DEV_SERVER_URL,
    rendererFile: resources.rendererFile,
  });

  const activePolicy = policy;
  installPermissionHandlers(session.defaultSession);
  app.on("web-contents-created", (_event, contents) => {
    installWebContentsGuards(contents, activePolicy);
  });

  const injected = readInjectedBackend();
  let payload: RuntimeConfigPayload;

  if (injected) {
    payload = {
      apiBaseUrl: injected.apiBaseUrl,
      appToken: injected.token,
      platform: process.platform,
      appVersion: app.getVersion(),
    };
  } else {
    const port = await findFreePort();
    const logFile = join(app.getPath("logs"), "backend.log");

    backend = new ManagedBackend(
      buildBackendCommand({
        backendDir: resources.backendDir,
        port,
        dataDir,
        environment: app.isPackaged ? "production" : "development",
        // The renderer is served from file://, so the browser sends
        // "Origin: null"; without this the packaged window cannot call the API.
        corsOrigins: DEV_SERVER_URL ? [new URL(DEV_SERVER_URL).origin] : ["null"],
      }),
      { healthUrl: `http://127.0.0.1:${port}/health/live`, logFile },
    );

    await backend.start();

    const token = await waitForFileContents(join(dataDir, "app_token"));
    payload = buildRuntimePayload({
      port,
      token,
      appVersion: app.getVersion(),
    });
  }

  ipcMain.handle(IPC_CHANNELS.runtimeConfig, (event, ...args: unknown[]) => {
    assertNoArguments(args);
    if (!isTrustedSender(event.senderFrame?.url, activePolicy)) {
      throw new Error("Untrusted renderer requested runtime configuration.");
    }
    return payload;
  });

  ipcMain.handle(IPC_CHANNELS.chooseDirectory, async (event, ...args: unknown[]) => {
    assertNoArguments(args);
    if (!isTrustedSender(event.senderFrame?.url, activePolicy)) {
      throw new Error("Untrusted renderer requested a directory dialog.");
    }
    return chooseDirectory(dialog, app.getPath("documents"));
  });

  ipcMain.handle(IPC_CHANNELS.chooseModelsDirectory, async (event, ...args: unknown[]) => {
    assertNoArguments(args);
    if (!isTrustedSender(event.senderFrame?.url, activePolicy)) {
      throw new Error("Untrusted renderer requested a directory dialog.");
    }
    return chooseDirectory(
      dialog,
      app.getPath("documents"),
      "Select the folder that contains your GGUF models",
    );
  });

  if (!DEV_SERVER_URL) {
    applyContentSecurityPolicy();
  }

  if (SMOKE_MODE === "backend" || SMOKE_MODE === "full") {
    await runSmoke(SMOKE_MODE, payload, resources, activePolicy);
    return;
  }

  mainWindow = createMainWindow(resources, activePolicy).window;
  mainWindow.on("closed", () => {
    mainWindow = null;
  });
}

// In development a stale window must not swallow the new instance; each dev
// run has its own backend and renderer ports.
const hasLock = DEV_SERVER_URL ? true : app.requestSingleInstanceLock();
if (!hasLock) {
  app.quit();
} else {
  app.on("second-instance", () => {
    if (mainWindow) {
      if (mainWindow.isMinimized()) {
        mainWindow.restore();
      }
      mainWindow.focus();
    }
  });

  app.whenReady().then(bootstrap).catch((error: unknown) => {
    const message = error instanceof Error ? error.message : String(error);
    if (SMOKE_MODE) {
      process.stderr.write(`smoke failed: ${message}\n`);
      void shutdown(1);
      return;
    }
    dialog.showErrorBox("AI Presentation Studio could not start", message);
    app.quit();
  });

  app.on("activate", () => {
    if (BrowserWindow.getAllWindows().length === 0 && backend?.running && resources && policy) {
      mainWindow = createMainWindow(resources, policy).window;
    }
  });

  app.on("window-all-closed", () => {
    if (process.platform !== "darwin") {
      app.quit();
    }
  });

  app.on("before-quit", (event) => {
    if (quitting || !backend) {
      return;
    }
    event.preventDefault();
    quitting = true;
    void backend.stop().finally(() => app.quit());
  });
}

import { app, BrowserWindow, dialog, ipcMain, session } from "electron";
import { join, resolve } from "node:path";

import { IPC_CHANNELS, assertNoArguments, type RuntimeConfigPayload } from "../shared/ipc";
import { ManagedBackend, buildBackendCommand } from "./backend";
import { buildRuntimePayload, isTrustedSender, waitForFileContents } from "./runtime";
import { allowedOrigins, findFreePort } from "./security";
import { buildWindowOptions, installWebContentsGuards } from "./window";

const DEV_SERVER_URL = process.env.APS_RENDERER_URL;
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

function createMainWindow(resources: ResourcePaths, origins: string[]): BrowserWindow {
  const window = new BrowserWindow(
    buildWindowOptions({
      preloadPath: resources.preloadPath,
      devServerUrl: DEV_SERVER_URL,
      rendererFile: resources.rendererFile,
      origins,
    }),
  );

  installWebContentsGuards(window.webContents, origins);
  window.once("ready-to-show", () => window.show());

  if (DEV_SERVER_URL) {
    void window.loadURL(DEV_SERVER_URL);
  } else {
    void window.loadFile(resources.rendererFile);
  }

  return window;
}

async function bootstrap(): Promise<void> {
  const resources = resolveResources();
  const dataDir = process.env.APS_DATA_DIR ?? join(app.getPath("userData"), "data");
  const origins = allowedOrigins(DEV_SERVER_URL);

  const port = await findFreePort();
  const logFile = join(app.getPath("logs"), "backend.log");

  backend = new ManagedBackend(
    buildBackendCommand({
      backendDir: resources.backendDir,
      port,
      dataDir,
      environment: app.isPackaged ? "production" : "development",
    }),
    { healthUrl: `http://127.0.0.1:${port}/health/live`, logFile },
  );

  await backend.start();

  const token = await waitForFileContents(join(dataDir, "app_token"));
  const payload: RuntimeConfigPayload = buildRuntimePayload({
    port,
    token,
    appVersion: app.getVersion(),
  });

  ipcMain.handle(IPC_CHANNELS.runtimeConfig, (event, ...args: unknown[]) => {
    assertNoArguments(args);
    if (!isTrustedSender(event.senderFrame?.url, origins)) {
      throw new Error("Untrusted renderer requested runtime configuration.");
    }
    return payload;
  });

  if (!DEV_SERVER_URL) {
    applyContentSecurityPolicy();
  }

  mainWindow = createMainWindow(resources, origins);
  mainWindow.on("closed", () => {
    mainWindow = null;
  });
}

const hasLock = app.requestSingleInstanceLock();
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
    dialog.showErrorBox("AI Presentation Studio could not start", message);
    app.quit();
  });

  app.on("activate", () => {
    if (BrowserWindow.getAllWindows().length === 0 && backend?.running) {
      mainWindow = createMainWindow(resolveResources(), allowedOrigins(DEV_SERVER_URL));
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

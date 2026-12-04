export interface RuntimeConfig {
  apiBaseUrl: string;
  appToken: string;
  platform: string;
  appVersion: string;
}

interface DesktopBridge {
  getRuntimeConfig(): Promise<RuntimeConfig>;
}

declare global {
  interface Window {
    aps?: DesktopBridge;
  }
}

const BROWSER_FALLBACK: RuntimeConfig = {
  apiBaseUrl: import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8756",
  appToken: import.meta.env.VITE_APP_TOKEN ?? "",
  platform: "browser",
  appVersion: "dev",
};

/**
 * Inside Electron the preload bridge supplies the port and token chosen by the
 * main process. A plain browser (vite dev server) falls back to build-time env
 * values, which are development-only conveniences.
 */
export async function loadRuntimeConfig(): Promise<RuntimeConfig> {
  if (window.aps) {
    return window.aps.getRuntimeConfig();
  }
  return BROWSER_FALLBACK;
}

export interface RuntimeConfig {
  apiBaseUrl: string;
  appToken: string;
  platform: string;
  appVersion: string;
}

interface DesktopBridge {
  getRuntimeConfig(): Promise<RuntimeConfig>;
  /** Native folder picker. Returns null when the user cancels. */
  chooseProjectDirectory(): Promise<string | null>;
  /** Native folder picker for the local GGUF catalogue. */
  chooseModelsDirectory(): Promise<string | null>;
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

/** True when the renderer runs inside Electron with the preload bridge. */
export function hasDesktopBridge(): boolean {
  return typeof window.aps?.chooseProjectDirectory === "function";
}

/** Ask the desktop shell for a folder; the renderer never touches the filesystem. */
export async function chooseProjectDirectory(): Promise<string | null> {
  if (!window.aps) {
    return null;
  }
  return window.aps.chooseProjectDirectory();
}

/** Ask the desktop shell for the folder that holds local GGUF models. */
export async function chooseModelsDirectory(): Promise<string | null> {
  if (!window.aps?.chooseModelsDirectory) {
    return null;
  }
  return window.aps.chooseModelsDirectory();
}

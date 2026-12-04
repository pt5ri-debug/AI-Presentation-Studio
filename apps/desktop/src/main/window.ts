import type { BrowserWindowConstructorOptions, WebContents } from "electron";

import { isAllowedNavigation, isSafeExternalUrl } from "./security";

export interface WindowConfig {
  preloadPath: string;
  devServerUrl?: string;
  rendererFile: string;
  origins: string[];
}

export function buildWindowOptions(config: WindowConfig): BrowserWindowConstructorOptions {
  return {
    width: 1280,
    height: 840,
    minWidth: 960,
    minHeight: 640,
    show: false,
    backgroundColor: "#f5f7fb",
    title: "AI Presentation Studio",
    webPreferences: {
      preload: config.preloadPath,
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      webSecurity: true,
      allowRunningInsecureContent: false,
      experimentalFeatures: false,
      spellcheck: true,
    },
  };
}

export function rendererTarget(config: WindowConfig): string {
  return config.devServerUrl ?? `file://${config.rendererFile}`;
}

/** Lock the window down: no popups, no off-origin navigation, no permissions. */
export function installWebContentsGuards(contents: WebContents, origins: string[]): void {
  contents.setWindowOpenHandler(({ url }) => {
    if (isSafeExternalUrl(url)) {
      void import("electron").then(({ shell }) => shell.openExternal(url));
    }
    return { action: "deny" };
  });

  contents.on("will-navigate", (event, url) => {
    if (!isAllowedNavigation(url, origins)) {
      event.preventDefault();
    }
  });

  contents.on("will-attach-webview", (event) => {
    event.preventDefault();
  });

  contents.session.setPermissionRequestHandler((_webContents, _permission, callback) => {
    callback(false);
  });
}

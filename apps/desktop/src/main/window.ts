import type { BrowserWindowConstructorOptions, Session, WebContents } from "electron";

import { isAllowedNavigation, isSafeExternalUrl, type NavigationPolicy } from "./security";

export interface WindowConfig {
  preloadPath: string;
  devServerUrl?: string;
  rendererFile: string;
  policy: NavigationPolicy;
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

/** Lock the window down: no popups, no off-policy navigation, no webviews. */
export function installWebContentsGuards(
  contents: WebContents,
  policy: NavigationPolicy,
): void {
  contents.setWindowOpenHandler(({ url }) => {
    if (isSafeExternalUrl(url)) {
      void import("electron")
        .then(({ shell }) => shell.openExternal(url))
        .catch(() => undefined);
    }
    return { action: "deny" };
  });

  const blockOffPolicyNavigation = (event: { preventDefault: () => void }, url: string) => {
    if (!isAllowedNavigation(url, policy)) {
      event.preventDefault();
    }
  };

  contents.on("will-navigate", blockOffPolicyNavigation);
  contents.on("will-redirect", blockOffPolicyNavigation);

  contents.on("will-attach-webview", (event) => {
    event.preventDefault();
  });
}

/** The app never needs camera, microphone, notifications, geolocation, etc. */
export function installPermissionHandlers(session: Session): void {
  session.setPermissionRequestHandler((_webContents, _permission, callback) => {
    callback(false);
  });
  session.setPermissionCheckHandler(() => false);
}

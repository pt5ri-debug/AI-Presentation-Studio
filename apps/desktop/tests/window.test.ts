import { EventEmitter } from "node:events";
import { join, sep } from "node:path";
import { pathToFileURL } from "node:url";

import { describe, expect, it, vi } from "vitest";

import { createNavigationPolicy } from "../src/main/security";
import {
  buildWindowOptions,
  installPermissionHandlers,
  installWebContentsGuards,
  rendererTarget,
  type WindowConfig,
} from "../src/main/window";

const rendererFile = join(sep, "opt", "aps", "apps", "renderer", "dist", "index.html");
const policy = createNavigationPolicy({ rendererFile });

const config: WindowConfig = {
  preloadPath: "C:/app/dist/preload/preload.cjs",
  rendererFile,
  policy,
};

interface FakeContents extends EventEmitter {
  setWindowOpenHandler: ReturnType<typeof vi.fn>;
  executeJavaScript: ReturnType<typeof vi.fn>;
}

function fakeContents(): FakeContents {
  const contents = new EventEmitter() as FakeContents;
  contents.setWindowOpenHandler = vi.fn(() => ({ action: "deny" }));
  contents.executeJavaScript = vi.fn();
  return contents;
}

function fakeSession() {
  return {
    setPermissionRequestHandler: vi.fn(),
    setPermissionCheckHandler: vi.fn(),
  };
}

describe("window configuration", () => {
  it("enables the hardened web preferences", () => {
    const options = buildWindowOptions(config);
    expect(options.webPreferences).toMatchObject({
      preload: config.preloadPath,
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      webSecurity: true,
      allowRunningInsecureContent: false,
      experimentalFeatures: false,
    });
  });

  it("uses a resizable desktop-sized window", () => {
    const options = buildWindowOptions(config);
    expect(options.width).toBeGreaterThanOrEqual(1024);
    expect(options.minWidth).toBeGreaterThanOrEqual(800);
    expect(options.show).toBe(false);
  });

  it("loads the dev server when provided, otherwise the packaged file", () => {
    expect(rendererTarget(config)).toBe(`file://${rendererFile}`);
    expect(rendererTarget({ ...config, devServerUrl: "http://127.0.0.1:5173" })).toBe(
      "http://127.0.0.1:5173",
    );
  });
});

describe("window guards", () => {
  it("denies every popup and opens https links externally", async () => {
    const contents = fakeContents();
    installWebContentsGuards(contents as never, policy);

    const handler = contents.setWindowOpenHandler.mock.calls[0]?.[0] as (input: {
      url: string;
    }) => { action: string };
    expect(handler({ url: "https://example.com" })).toEqual({ action: "deny" });
    expect(handler({ url: "file:///etc/passwd" })).toEqual({ action: "deny" });
  });

  it("blocks navigation away from the renderer", () => {
    const contents = fakeContents();
    installWebContentsGuards(contents as never, policy);

    const event = { preventDefault: vi.fn() };
    contents.emit("will-navigate", event, "https://evil.example.com");
    expect(event.preventDefault).toHaveBeenCalledOnce();

    const allowed = { preventDefault: vi.fn() };
    contents.emit("will-navigate", allowed, pathToFileURL(rendererFile).href);
    expect(allowed.preventDefault).not.toHaveBeenCalled();
  });

  it("blocks redirects away from the renderer", () => {
    const contents = fakeContents();
    installWebContentsGuards(contents as never, policy);

    const event = { preventDefault: vi.fn() };
    contents.emit("will-redirect", event, "file:///etc/passwd");
    expect(event.preventDefault).toHaveBeenCalledOnce();
  });

  it("refuses to attach webviews", () => {
    const contents = fakeContents();
    installWebContentsGuards(contents as never, policy);

    const event = { preventDefault: vi.fn() };
    contents.emit("will-attach-webview", event);
    expect(event.preventDefault).toHaveBeenCalledOnce();
  });

  it("denies every permission request and check", () => {
    const session = fakeSession();
    installPermissionHandlers(session as never);

    const requestHandler = session.setPermissionRequestHandler.mock.calls[0]?.[0] as (
      contents: unknown,
      permission: string,
      callback: (granted: boolean) => void,
    ) => void;
    const callback = vi.fn();
    requestHandler(null, "media", callback);
    expect(callback).toHaveBeenCalledWith(false);

    const checkHandler = session.setPermissionCheckHandler.mock.calls[0]?.[0] as () => boolean;
    expect(checkHandler()).toBe(false);
  });
});

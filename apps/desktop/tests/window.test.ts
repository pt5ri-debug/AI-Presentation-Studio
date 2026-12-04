import { describe, expect, it } from "vitest";

import { buildWindowOptions, rendererTarget, type WindowConfig } from "../src/main/window";

const config: WindowConfig = {
  preloadPath: "C:/app/dist/preload/preload.cjs",
  rendererFile: "C:/app/renderer/index.html",
  origins: ["file://"],
};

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
    expect(rendererTarget(config)).toBe("file://C:/app/renderer/index.html");
    expect(rendererTarget({ ...config, devServerUrl: "http://127.0.0.1:5173" })).toBe(
      "http://127.0.0.1:5173",
    );
  });
});

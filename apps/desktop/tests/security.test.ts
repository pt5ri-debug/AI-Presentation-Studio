import { join, sep } from "node:path";
import { pathToFileURL } from "node:url";

import { describe, expect, it } from "vitest";

import {
  createNavigationPolicy,
  findFreePort,
  isAllowedNavigation,
  isSafeExternalUrl,
} from "../src/main/security";

const rendererFile = join(sep, "opt", "aps", "apps", "renderer", "dist", "index.html");
const fileUrl = (path: string) => pathToFileURL(path).href;

describe("security helpers", () => {
  it("allocates a free loopback port", async () => {
    const port = await findFreePort();
    expect(port).toBeGreaterThan(1023);
    expect(port).toBeLessThan(65536);
  });

  it("builds the allowed origin list", () => {
    expect(createNavigationPolicy({ rendererFile }).origins).toEqual(["file://"]);
    expect(
      createNavigationPolicy({ rendererFile, devServerUrl: "http://127.0.0.1:5173" }).origins,
    ).toEqual(["file://", "http://127.0.0.1:5173"]);
    expect(
      createNavigationPolicy({ rendererFile, devServerUrl: "not a url" }).origins,
    ).toEqual(["file://"]);
  });

  it("allows the bundled renderer and the dev server only", () => {
    const policy = createNavigationPolicy({
      rendererFile,
      devServerUrl: "http://127.0.0.1:5173",
    });

    expect(isAllowedNavigation(fileUrl(rendererFile), policy)).toBe(true);
    expect(isAllowedNavigation("http://127.0.0.1:5173/index.html", policy)).toBe(true);
    expect(isAllowedNavigation("https://evil.example.com", policy)).toBe(false);
    expect(isAllowedNavigation("http://127.0.0.1:9999", policy)).toBe(false);
    expect(isAllowedNavigation("javascript:alert(1)", policy)).toBe(false);
    expect(isAllowedNavigation("", policy)).toBe(false);
  });

  it("rejects file URLs outside the renderer directory", () => {
    const policy = createNavigationPolicy({ rendererFile });

    expect(isAllowedNavigation("file:///etc/passwd", policy)).toBe(false);
    expect(isAllowedNavigation(fileUrl(join(sep, "opt", "aps", "secrets.txt")), policy)).toBe(
      false,
    );
    expect(isAllowedNavigation(fileUrl(join(sep, "opt", "aps", "apps", "renderer")), policy)).toBe(
      false,
    );
  });

  it("only treats https links as safe to open externally", () => {
    expect(isSafeExternalUrl("https://docs.example.com")).toBe(true);
    expect(isSafeExternalUrl("http://docs.example.com")).toBe(false);
    expect(isSafeExternalUrl("file:///etc/passwd")).toBe(false);
    expect(isSafeExternalUrl("not a url")).toBe(false);
  });
});

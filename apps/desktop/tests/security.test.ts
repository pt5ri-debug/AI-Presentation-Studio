import { describe, expect, it } from "vitest";

import {
  allowedOrigins,
  findFreePort,
  isAllowedNavigation,
  isSafeExternalUrl,
} from "../src/main/security";

describe("security helpers", () => {
  it("allocates a free loopback port", async () => {
    const port = await findFreePort();
    expect(port).toBeGreaterThan(1023);
    expect(port).toBeLessThan(65536);
  });

  it("builds the allowed origin list", () => {
    expect(allowedOrigins()).toEqual(["file://"]);
    expect(allowedOrigins("http://127.0.0.1:5173")).toEqual([
      "file://",
      "http://127.0.0.1:5173",
    ]);
    expect(allowedOrigins("not a url")).toEqual(["file://"]);
  });

  it("allows only bundled or dev-server navigation", () => {
    const origins = allowedOrigins("http://127.0.0.1:5173");
    expect(isAllowedNavigation("file:///app/index.html", origins)).toBe(true);
    expect(isAllowedNavigation("http://127.0.0.1:5173/index.html", origins)).toBe(true);
    expect(isAllowedNavigation("https://evil.example.com", origins)).toBe(false);
    expect(isAllowedNavigation("http://127.0.0.1:9999", origins)).toBe(false);
    expect(isAllowedNavigation("javascript:alert(1)", origins)).toBe(false);
    expect(isAllowedNavigation("", origins)).toBe(false);
  });

  it("only treats https links as safe to open externally", () => {
    expect(isSafeExternalUrl("https://docs.example.com")).toBe(true);
    expect(isSafeExternalUrl("http://docs.example.com")).toBe(false);
    expect(isSafeExternalUrl("file:///etc/passwd")).toBe(false);
    expect(isSafeExternalUrl("not a url")).toBe(false);
  });
});

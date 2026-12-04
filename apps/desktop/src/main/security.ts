import { createServer } from "node:net";

/** Ask the OS for an unused loopback port so two app instances never collide. */
export function findFreePort(host = "127.0.0.1"): Promise<number> {
  return new Promise((resolve, reject) => {
    const server = createServer();
    server.unref();
    server.on("error", reject);
    server.listen(0, host, () => {
      const address = server.address();
      if (address === null || typeof address === "string") {
        server.close(() => reject(new Error("Unable to allocate a local port.")));
        return;
      }
      const { port } = address;
      server.close(() => resolve(port));
    });
  });
}

/** Origins the renderer may navigate to (dev server plus packaged file app). */
export function allowedOrigins(devServerUrl?: string): string[] {
  const origins = new Set<string>(["file://"]);
  if (devServerUrl) {
    try {
      origins.add(new URL(devServerUrl).origin);
    } catch {
      // Ignore malformed dev URLs; navigation stays locked to file://.
    }
  }
  return [...origins];
}

export function isAllowedNavigation(target: string, origins: string[]): boolean {
  try {
    const url = new URL(target);
    if (url.protocol === "file:") {
      return origins.includes("file://");
    }
    return origins.includes(url.origin);
  } catch {
    return false;
  }
}

export function isSafeExternalUrl(target: string): boolean {
  try {
    return new URL(target).protocol === "https:";
  } catch {
    return false;
  }
}

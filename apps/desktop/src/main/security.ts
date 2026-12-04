import { createServer } from "node:net";
import { dirname, isAbsolute, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";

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

export interface NavigationPolicy {
  /** Origins the renderer may navigate to (the dev server, when running). */
  origins: string[];
  /** Absolute path of the bundled renderer entry point. */
  rendererFile: string;
}

export interface NavigationPolicyInput {
  devServerUrl?: string;
  rendererFile: string;
}

export function createNavigationPolicy(input: NavigationPolicyInput): NavigationPolicy {
  const origins = new Set<string>(["file://"]);
  if (input.devServerUrl) {
    try {
      origins.add(new URL(input.devServerUrl).origin);
    } catch {
      // Malformed dev URL: navigation stays locked to the bundled renderer.
    }
  }
  return { origins: [...origins], rendererFile: input.rendererFile };
}

/**
 * A `file://` target is only trusted when it resolves inside the directory that
 * holds the bundled renderer, so `file:///etc/passwd` and friends stay blocked.
 */
function isInsideRendererDir(url: URL, rendererFile: string): boolean {
  let target: string;
  try {
    target = fileURLToPath(url);
  } catch {
    return false;
  }
  const root = resolve(dirname(rendererFile));
  const relativePath = relative(root, resolve(target));
  return relativePath !== "" && !relativePath.startsWith("..") && !isAbsolute(relativePath);
}

export function isAllowedNavigation(target: string, policy: NavigationPolicy): boolean {
  let url: URL;
  try {
    url = new URL(target);
  } catch {
    return false;
  }
  if (url.protocol === "file:") {
    return policy.origins.includes("file://") && isInsideRendererDir(url, policy.rendererFile);
  }
  return policy.origins.includes(url.origin);
}

export function isSafeExternalUrl(target: string): boolean {
  try {
    return new URL(target).protocol === "https:";
  } catch {
    return false;
  }
}

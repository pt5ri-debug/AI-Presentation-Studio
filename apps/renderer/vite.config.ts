import { defineConfig, type Plugin } from "vitest/config";
import react from "@vitejs/plugin-react";

/**
 * Vite injects an inline module preamble for HMR, which the production CSP in
 * index.html forbids. Relax the policy for the dev server only.
 */
function devContentSecurityPolicy(): Plugin {
  const apiOrigin = (() => {
    try {
      return process.env.VITE_API_BASE_URL
        ? new URL(process.env.VITE_API_BASE_URL).origin
        : "";
    } catch {
      return "";
    }
  })();

  const policy = [
    "default-src 'self'",
    "script-src 'self' 'unsafe-inline'",
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data:",
    [
      "connect-src 'self' http://127.0.0.1:* ws://127.0.0.1:* http://localhost:* ws://localhost:*",
      apiOrigin,
    ]
      .filter(Boolean)
      .join(" "),
  ].join("; ");

  return {
    name: "aps-dev-csp",
    apply: "serve",
    transformIndexHtml(html) {
      return html.replace(
        /content="default-src[^"]*"/,
        `content="${policy.replaceAll('"', "&quot;")}"`,
      );
    },
  };
}

/**
 * Browser-based development (`vite` in a plain browser) proxies the local API so
 * the page and the API share an origin and no CORS entry is needed.
 */
const backendOrigin = process.env.VITE_BACKEND_ORIGIN ?? "http://127.0.0.1:8756";

export default defineConfig({
  // The packaged window loads the bundle from file://, so asset URLs must be
  // relative; "/assets/..." resolves to the filesystem root and renders blank.
  base: "./",
  plugins: [react(), devContentSecurityPolicy()],
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    allowedHosts: [".prod-runtime.all-hands.dev", "localhost", "127.0.0.1"],
    proxy: {
      "/api": { target: backendOrigin, changeOrigin: false },
      "/health": { target: backendOrigin, changeOrigin: false },
    },
  },
  build: {
    outDir: "dist",
    sourcemap: true,
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./tests/setup.ts"],
    css: false,
  },
});

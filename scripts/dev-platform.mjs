/**
 * Platform-specific command resolution for the development orchestrator.
 *
 * On Windows `npm` and `npx` are `.cmd` shims, which `spawn()` cannot execute
 * without a shell (CreateProcess only runs real executables). Resolving npm's
 * own entry point and Electron's binary keeps the orchestrator shell-free on
 * every platform.
 */
import { existsSync } from "node:fs";
import { join } from "node:path";

/**
 * @returns {{command: string, args: string[], shell?: boolean}}
 */
export function npmInvocation(
  args,
  { platform = process.platform, env = process.env, exists = existsSync } = {},
) {
  const cli = env.npm_execpath;
  if (cli && exists(cli)) {
    return { command: process.execPath, args: [cli, ...args] };
  }
  return platform === "win32"
    ? { command: "npm.cmd", args, shell: true }
    : { command: "npm", args };
}

export function electronBinary(
  root,
  { platform = process.platform, exists = existsSync, loadPackage } = {},
) {
  const candidates = [];
  if (loadPackage) {
    const exported = loadPackage();
    if (typeof exported === "string") {
      candidates.push(exported);
    }
  }
  candidates.push(
    join(root, "node_modules", "electron", "dist", platform === "win32" ? "electron.exe" : "electron"),
  );

  const found = candidates.find((candidate) => exists(candidate));
  if (!found) {
    throw new Error("Electron binary is missing; run `npm install` or `npm rebuild electron`.");
  }
  return found;
}

/**
 * The backend runs from its own virtualenv; falling back to a system
 * interpreter only ever produces `ModuleNotFoundError`, so fail with the fix.
 */
export function pythonPath(
  backendDir,
  { platform = process.platform, env = process.env, exists = existsSync } = {},
) {
  if (env.APS_PYTHON) {
    return env.APS_PYTHON;
  }
  const venv = join(
    backendDir,
    ".venv",
    platform === "win32" ? "Scripts" : "bin",
    platform === "win32" ? "python.exe" : "python",
  );
  if (exists(venv)) {
    return venv;
  }
  throw new Error(
    `Backend virtual environment not found at ${venv}.\n` +
      "Run `npm run backend:install` once, then start again " +
      "(or set APS_PYTHON to an interpreter with backend/requirements-dev.txt installed).",
  );
}

/** Windows has no POSIX signals, so terminate the whole process tree instead. */
export function killTree(child, { platform = process.platform, spawn } = {}) {
  if (child.exitCode !== null || child.signalCode !== null) {
    return;
  }
  if (platform === "win32") {
    spawn("taskkill", ["/pid", String(child.pid), "/T", "/F"], { stdio: "ignore" });
    return;
  }
  child.kill("SIGTERM");
}

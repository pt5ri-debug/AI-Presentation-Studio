import assert from "node:assert/strict";
import { join } from "node:path";
import { test } from "node:test";

import {
  electronBinary,
  killTree,
  npmInvocation,
  pythonPath,
  pythonVersionSupported,
} from "./dev-platform.mjs";

const never = () => false;
const always = () => true;

test("npm runs through node with npm's own entry point when npm_execpath is set", () => {
  const result = npmInvocation(["run", "dev"], {
    platform: "win32",
    env: { npm_execpath: "C:\\node\\npm-cli.js" },
    exists: always,
  });

  assert.equal(result.command, process.execPath);
  assert.deepEqual(result.args, ["C:\\node\\npm-cli.js", "run", "dev"]);
  assert.equal(result.shell, undefined);
});

test("npm falls back to the .cmd shim with a shell on Windows", () => {
  const result = npmInvocation(["run", "dev"], { platform: "win32", env: {}, exists: never });

  assert.deepEqual(result, { command: "npm.cmd", args: ["run", "dev"], shell: true });
});

test("npm uses the binary directly on POSIX", () => {
  const result = npmInvocation(["test"], { platform: "linux", env: {}, exists: never });

  assert.deepEqual(result, { command: "npm", args: ["test"] });
});

test("a stale npm_execpath falls back instead of failing", () => {
  const result = npmInvocation([], { platform: "linux", env: { npm_execpath: "/gone" }, exists: never });

  assert.equal(result.command, "npm");
});

test("electron resolves the binary exported by the package", () => {
  const path = electronBinary("/repo", {
    platform: "linux",
    exists: (candidate) => candidate === "/repo/node_modules/electron/dist/electron",
    loadPackage: () => "/repo/node_modules/electron/dist/electron",
  });

  assert.equal(path, "/repo/node_modules/electron/dist/electron");
});

test("electron falls back to the packaged dist path on Windows", () => {
  const expected = join("C:\\repo", "node_modules", "electron", "dist", "electron.exe");
  const path = electronBinary("C:\\repo", {
    platform: "win32",
    exists: (candidate) => candidate === expected,
    loadPackage: () => "C:\\missing\\electron.exe",
  });

  assert.equal(path, expected);
});

test("electron reports a clear error when the binary is missing", () => {
  assert.throws(
    () => electronBinary("/repo", { platform: "linux", exists: never, loadPackage: () => null }),
    /Electron binary is missing/,
  );
});

test("python resolves the virtualenv interpreter per platform", () => {
  assert.equal(
    pythonPath("/repo/backend", { platform: "linux", env: {}, exists: always }),
    join("/repo/backend", ".venv", "bin", "python"),
  );
  assert.equal(
    pythonPath("C:\\repo\\backend", { platform: "win32", env: {}, exists: always }),
    join("C:\\repo\\backend", ".venv", "Scripts", "python.exe"),
  );
});

test("python honours APS_PYTHON", () => {
  assert.equal(
    pythonPath("/repo/backend", { platform: "linux", env: { APS_PYTHON: "/usr/bin/python3" }, exists: never }),
    "/usr/bin/python3",
  );
});

test("a missing virtualenv fails with the install hint", () => {
  assert.throws(
    () => pythonPath("/repo/backend", { platform: "linux", env: {}, exists: never }),
    /npm run backend:install/,
  );
});

test("only Python 3.11 to 3.13 is accepted", () => {
  assert.equal(pythonVersionSupported("3.10"), false);
  assert.equal(pythonVersionSupported("3.11.9"), true);
  assert.equal(pythonVersionSupported("3.12"), true);
  assert.equal(pythonVersionSupported("3.13.1"), true);
  assert.equal(pythonVersionSupported("3.14"), false);
  assert.equal(pythonVersionSupported("3.15.0"), false);
  assert.equal(pythonVersionSupported(""), false);
  assert.equal(pythonVersionSupported("python"), false);
});

test("killTree terminates the process tree with taskkill on Windows", () => {
  const calls = [];
  killTree(
    { pid: 4242, exitCode: null, signalCode: null, kill: () => calls.push("kill") },
    { platform: "win32", spawn: (command, args) => calls.push([command, ...args]) },
  );

  assert.deepEqual(calls, [["taskkill", "/pid", "4242", "/T", "/F"]]);
});

test("killTree sends SIGTERM on POSIX and skips finished processes", () => {
  const signals = [];
  killTree(
    { pid: 1, exitCode: null, signalCode: null, kill: (signal) => signals.push(signal) },
    { platform: "linux", spawn: () => assert.fail("taskkill must not run on POSIX") },
  );
  killTree(
    { pid: 2, exitCode: 0, signalCode: null, kill: () => assert.fail("must not kill an exited child") },
    { platform: "linux", spawn: () => {} },
  );

  assert.deepEqual(signals, ["SIGTERM"]);
});

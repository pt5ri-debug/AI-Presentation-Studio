import { contextBridge } from "electron";

// Keep this bridge intentionally small. Add privileged APIs only with
// explicit validation and corresponding security tests.
contextBridge.exposeInMainWorld("desktop", {
  getAppVersion: (): string => process.env.npm_package_version ?? "0.1.0"
});

import { contextBridge, ipcRenderer } from "electron";

import { IPC_CHANNELS, type RuntimeConfigPayload } from "../shared/ipc";

/**
 * The only bridge between the sandboxed renderer and the main process. No Node
 * primitives, no filesystem access and no arbitrary channel names are exposed.
 */
const bridge = {
  getRuntimeConfig: (): Promise<RuntimeConfigPayload> =>
    ipcRenderer.invoke(IPC_CHANNELS.runtimeConfig),
};

contextBridge.exposeInMainWorld("aps", bridge);

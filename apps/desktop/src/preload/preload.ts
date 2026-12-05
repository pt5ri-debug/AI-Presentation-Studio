import { contextBridge, ipcRenderer } from "electron";

import { IPC_CHANNELS, type RuntimeConfigPayload } from "../shared/ipc";

/**
 * The only bridge between the sandboxed renderer and the main process. No Node
 * primitives, no filesystem access and no arbitrary channel names are exposed.
 */
const bridge = {
  getRuntimeConfig: (): Promise<RuntimeConfigPayload> =>
    ipcRenderer.invoke(IPC_CHANNELS.runtimeConfig),
  /** Native folder picker; resolves to null when the user cancels. */
  chooseProjectDirectory: (): Promise<string | null> =>
    ipcRenderer.invoke(IPC_CHANNELS.chooseDirectory),
  /** Native folder picker for the local GGUF catalogue. */
  chooseModelsDirectory: (): Promise<string | null> =>
    ipcRenderer.invoke(IPC_CHANNELS.chooseModelsDirectory),
};

contextBridge.exposeInMainWorld("aps", bridge);

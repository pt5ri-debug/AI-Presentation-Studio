/** IPC surface shared by the main process and the preload bridge. */

export const IPC_CHANNELS = {
  runtimeConfig: "runtime:config",
  chooseDirectory: "dialog:choose-directory",
  chooseModelsDirectory: "dialog:choose-models-directory",
} as const;

export type IpcChannel = (typeof IPC_CHANNELS)[keyof typeof IPC_CHANNELS];

export interface RuntimeConfigPayload {
  apiBaseUrl: string;
  appToken: string;
  platform: string;
  appVersion: string;
}

/** IPC handlers accept no arguments; reject anything else defensively. */
export function assertNoArguments(args: unknown[]): void {
  if (args.length > 0) {
    throw new Error("This IPC channel does not accept arguments.");
  }
}

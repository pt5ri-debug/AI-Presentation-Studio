import type { OpenDialogOptions, OpenDialogReturnValue } from "electron";

export interface DirectoryDialog {
  showOpenDialog(options: OpenDialogOptions): Promise<OpenDialogReturnValue>;
}

/**
 * Native folder picker for the project location field. The renderer only ever
 * receives the chosen path string; it never gains filesystem access.
 */
export async function chooseDirectory(
  dialog: DirectoryDialog,
  defaultPath?: string,
  title = "Select the project folder",
): Promise<string | null> {
  const result = await dialog.showOpenDialog({
    title,
    properties: ["openDirectory", "createDirectory"],
    defaultPath,
  });
  if (result.canceled) {
    return null;
  }
  return result.filePaths[0] ?? null;
}

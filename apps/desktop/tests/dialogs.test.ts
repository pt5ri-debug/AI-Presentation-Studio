import { describe, expect, it } from "vitest";

import { chooseDirectory } from "../src/main/dialogs";

const result = (filePaths: string[], canceled = false) => ({ canceled, filePaths });

describe("chooseDirectory", () => {
  it("asks for a folder and returns the chosen path", async () => {
    const calls: unknown[] = [];
    const dialog = {
      showOpenDialog: async (options: unknown) => {
        calls.push(options);
        return result(["C:/Users/owner/Documents/course"]);
      },
    };

    await expect(chooseDirectory(dialog, "C:/Users/owner/Documents")).resolves.toBe(
      "C:/Users/owner/Documents/course",
    );
    expect(calls).toHaveLength(1);
    expect(calls[0]).toMatchObject({
      properties: ["openDirectory", "createDirectory"],
      defaultPath: "C:/Users/owner/Documents",
    });
  });

  it("uses a custom title for the GGUF folder picker", async () => {
    const calls: unknown[] = [];
    const dialog = {
      showOpenDialog: async (options: unknown) => {
        calls.push(options);
        return result(["C:/Models/GGUF"]);
      },
    };

    await chooseDirectory(dialog, "C:/Users/owner/Documents", "Select GGUF models");

    expect(calls[0]).toMatchObject({ title: "Select GGUF models" });
  });

  it("returns null when the user cancels", async () => {
    const dialog = { showOpenDialog: async () => result([], true) };

    await expect(chooseDirectory(dialog)).resolves.toBeNull();
  });

  it("returns null when the dialog yields no path", async () => {
    const dialog = { showOpenDialog: async () => result([]) };

    await expect(chooseDirectory(dialog)).resolves.toBeNull();
  });
});

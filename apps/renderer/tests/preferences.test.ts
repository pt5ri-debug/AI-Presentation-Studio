import { describe, expect, it } from "vitest";

import {
  PREFERENCES_KEY,
  applyPreferences,
  defaultPreferences,
  loadPreferences,
  parsePreferences,
  resolveTheme,
  savePreferences,
} from "../src/state/preferences";

function memoryStorage(initial: Record<string, string> = {}): Storage {
  const data = new Map(Object.entries(initial));
  return {
    get length() {
      return data.size;
    },
    clear: () => data.clear(),
    getItem: (key: string) => data.get(key) ?? null,
    key: (index: number) => [...data.keys()][index] ?? null,
    removeItem: (key: string) => void data.delete(key),
    setItem: (key: string, value: string) => void data.set(key, value),
  };
}

describe("preferences", () => {
  it("falls back to defaults for missing or malformed values", () => {
    expect(parsePreferences(null)).toEqual(defaultPreferences);
    expect(parsePreferences("{not json")).toEqual(defaultPreferences);
    expect(parsePreferences(JSON.stringify({ theme: "neon", locale: "fr" }))).toEqual(
      defaultPreferences,
    );
  });

  it("reads and writes the stored preferences", () => {
    const storage = memoryStorage();
    savePreferences({ theme: "dark", locale: "ar" }, storage);

    expect(JSON.parse(storage.getItem(PREFERENCES_KEY) ?? "{}")).toEqual({
      theme: "dark",
      locale: "ar",
    });
    expect(loadPreferences(storage)).toEqual({ theme: "dark", locale: "ar" });
  });

  it("resolves the system theme against the OS preference", () => {
    expect(resolveTheme("system", true)).toBe("dark");
    expect(resolveTheme("system", false)).toBe("light");
    expect(resolveTheme("light", true)).toBe("light");
  });

  it("applies theme, language and direction to the document root", () => {
    const root = document.createElement("html");

    applyPreferences({ theme: "dark", locale: "ar" }, root, false);

    expect(root.dataset.theme).toBe("dark");
    expect(root.dataset.themePreference).toBe("dark");
    expect(root.lang).toBe("ar");
    expect(root.dir).toBe("rtl");
  });
});

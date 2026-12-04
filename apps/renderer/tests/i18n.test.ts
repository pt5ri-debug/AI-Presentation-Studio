import { describe, expect, it } from "vitest";

import {
  dictionaries,
  directionFor,
  formatDate,
  isLocale,
  supportedLocales,
  translate,
} from "../src/i18n";

describe("i18n", () => {
  it("keeps both dictionaries in sync", () => {
    const english = Object.keys(dictionaries.en).sort();
    const arabic = Object.keys(dictionaries.ar).sort();

    expect(arabic).toEqual(english);
  });

  it("has no empty translations", () => {
    for (const locale of supportedLocales) {
      for (const [key, value] of Object.entries(dictionaries[locale])) {
        expect(value.trim(), `${locale}.${key}`).not.toBe("");
      }
    }
  });

  it("maps locales to text directions", () => {
    expect(directionFor("en")).toBe("ltr");
    expect(directionFor("ar")).toBe("rtl");
  });

  it("recognises supported locales only", () => {
    expect(isLocale("ar")).toBe(true);
    expect(isLocale("fr")).toBe(false);
  });

  it("interpolates values and falls back to the key", () => {
    expect(translate("en", "daysCount", { count: 5 })).toBe("5 days");
    expect(translate("ar", "daysCount", { count: 5 })).toBe("5 أيام");
    expect(translate("en", "missing.key")).toBe("missing.key");
    expect(translate("ar", "daysCount", {})).toBe("{count} أيام");
  });

  it("formats dates per locale and ignores invalid input", () => {
    expect(formatDate("en", "2026-03-04T10:00:00Z")).toMatch(/2026/);
    expect(formatDate("ar", "2026-03-04T10:00:00Z")).not.toBe("");
    expect(formatDate("en", null)).toBe("");
    expect(formatDate("en", "not-a-date")).toBe("");
  });
});

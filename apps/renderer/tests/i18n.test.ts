import { describe, expect, it } from "vitest";

import {
  dictionaries,
  directionFor,
  isLocale,
  localeDirection,
  supportedLocales,
  translate,
} from "../src/i18n";

describe("i18n", () => {
  it("supports English and Arabic", () => {
    expect(supportedLocales).toEqual(["en", "ar"]);
    expect(isLocale("ar")).toBe(true);
    expect(isLocale("fr")).toBe(false);
  });

  it("keeps both dictionaries in sync", () => {
    const englishKeys = Object.keys(dictionaries.en).sort();
    const arabicKeys = Object.keys(dictionaries.ar).sort();
    expect(arabicKeys).toEqual(englishKeys);
  });

  it("has no empty translations", () => {
    for (const locale of supportedLocales) {
      for (const [key, value] of Object.entries(dictionaries[locale])) {
        expect(value.trim(), `${locale}.${key}`).not.toBe("");
      }
    }
  });

  it("translates known keys", () => {
    expect(translate("en", "create")).toBe("Create project");
    expect(translate("ar", "create")).toBe("إنشاء المشروع");
  });

  it("falls back to English then to the key itself", () => {
    expect(translate("ar", "thisKeyDoesNotExist")).toBe("thisKeyDoesNotExist");
  });

  it("maps locales to text direction", () => {
    expect(directionFor("en")).toBe("ltr");
    expect(directionFor("ar")).toBe("rtl");
    expect(localeDirection).toEqual({ en: "ltr", ar: "rtl" });
  });
});

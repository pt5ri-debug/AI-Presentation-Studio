import { isLocale, type Locale } from "../i18n";

export type Theme = "light" | "dark" | "system";

export interface Preferences {
  theme: Theme;
  locale: Locale;
}

export const PREFERENCES_KEY = "aps.preferences";

const THEMES: Theme[] = ["light", "dark", "system"];

export const defaultPreferences: Preferences = { theme: "system", locale: "en" };

function isTheme(value: unknown): value is Theme {
  return typeof value === "string" && (THEMES as string[]).includes(value);
}

export function parsePreferences(raw: string | null): Preferences {
  if (!raw) {
    return defaultPreferences;
  }
  try {
    const parsed = JSON.parse(raw) as Partial<Preferences>;
    return {
      theme: isTheme(parsed.theme) ? parsed.theme : defaultPreferences.theme,
      locale: typeof parsed.locale === "string" && isLocale(parsed.locale)
        ? parsed.locale
        : defaultPreferences.locale,
    };
  } catch {
    return defaultPreferences;
  }
}

export function loadPreferences(storage: Storage | undefined = globalThis.localStorage): Preferences {
  if (!storage) {
    return defaultPreferences;
  }
  return parsePreferences(storage.getItem(PREFERENCES_KEY));
}

export function savePreferences(
  preferences: Preferences,
  storage: Storage | undefined = globalThis.localStorage,
): void {
  storage?.setItem(PREFERENCES_KEY, JSON.stringify(preferences));
}

export function resolveTheme(theme: Theme, prefersDark: boolean): "light" | "dark" {
  return theme === "system" ? (prefersDark ? "dark" : "light") : theme;
}

export function applyPreferences(
  preferences: Preferences,
  root: HTMLElement = document.documentElement,
  prefersDark = globalThis.matchMedia?.("(prefers-color-scheme: dark)").matches ?? false,
): void {
  root.dataset.theme = resolveTheme(preferences.theme, prefersDark);
  root.dataset.themePreference = preferences.theme;
  root.lang = preferences.locale;
  root.dir = preferences.locale === "ar" ? "rtl" : "ltr";
}

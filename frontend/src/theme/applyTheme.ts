import { DENSITY_TOKENS, DensityMode, THEMES, ThemePreset } from "./themes";

export const THEME_STORAGE_KEY = "askql_theme_prefs_v1";

export interface ThemePreferences {
  presetId: string;
  accentOverride: string | null;
  density: DensityMode;
}

export function getSystemDefaultPresetId(): string {
  try {
    if (
      typeof window !== "undefined" &&
      typeof window.matchMedia === "function" &&
      window.matchMedia("(prefers-color-scheme: light)").matches
    ) {
      return "daylight";
    }
  } catch {
    // Ignore matchMedia failures
  }
  return "midnight";
}

export function getDefaultThemePreferences(): ThemePreferences {
  return {
    presetId: getSystemDefaultPresetId(),
    accentOverride: null,
    density: "comfortable",
  };
}

export function loadThemePreferences(): ThemePreferences {
  const defaults = getDefaultThemePreferences();
  try {
    const raw = window.localStorage.getItem(THEME_STORAGE_KEY);
    if (!raw) return defaults;
    const parsed = JSON.parse(raw) as Partial<ThemePreferences>;
    const validPreset = THEMES.some((t) => t.id === parsed.presetId)
      ? (parsed.presetId as string)
      : defaults.presetId;
    const validDensity: DensityMode =
      parsed.density === "compact" || parsed.density === "comfortable"
        ? parsed.density
        : defaults.density;
    const validAccent =
      typeof parsed.accentOverride === "string" && /^#[0-9a-fA-F]{6}$/.test(parsed.accentOverride)
        ? parsed.accentOverride
        : null;
    return {
      presetId: validPreset,
      accentOverride: validAccent,
      density: validDensity,
    };
  } catch {
    return defaults;
  }
}

export function saveThemePreferences(prefs: ThemePreferences): void {
  try {
    window.localStorage.setItem(THEME_STORAGE_KEY, JSON.stringify(prefs));
  } catch {
    // Ignore storage errors (private mode, quota, etc.)
  }
}

function hexToContrast(hex: string): string {
  const clean = hex.replace("#", "");
  if (clean.length !== 6) return "#ffffff";
  const r = parseInt(clean.slice(0, 2), 16);
  const g = parseInt(clean.slice(2, 4), 16);
  const b = parseInt(clean.slice(4, 6), 16);
  const yiq = (r * 299 + g * 587 + b * 114) / 1000;
  return yiq >= 150 ? "#000000" : "#ffffff";
}

function hexToSoft(hex: string): string {
  const clean = hex.replace("#", "");
  if (clean.length !== 6) return "rgba(79, 139, 249, 0.16)";
  const r = parseInt(clean.slice(0, 2), 16);
  const g = parseInt(clean.slice(2, 4), 16);
  const b = parseInt(clean.slice(4, 6), 16);
  return `rgba(${r}, ${g}, ${b}, 0.16)`;
}

export function resolveThemePreset(presetId: string): ThemePreset {
  return THEMES.find((t) => t.id === presetId) ?? THEMES[0];
}

export function applyThemePreferences(prefs: ThemePreferences): void {
  if (typeof document === "undefined") return;
  const root = document.documentElement;
  const preset = resolveThemePreset(prefs.presetId);

  for (const [key, value] of Object.entries(preset.tokens)) {
    root.style.setProperty(key, value);
  }

  if (prefs.accentOverride) {
    root.style.setProperty("--accent", prefs.accentOverride);
    root.style.setProperty("--accent-contrast", hexToContrast(prefs.accentOverride));
    root.style.setProperty("--accent-soft", hexToSoft(prefs.accentOverride));
    root.style.setProperty("--chart-1", prefs.accentOverride);
  }

  const densityTokens = DENSITY_TOKENS[prefs.density] ?? DENSITY_TOKENS.comfortable;
  for (const [key, value] of Object.entries(densityTokens)) {
    root.style.setProperty(key, value);
  }

  root.dataset.theme = preset.id;
  root.dataset.density = prefs.density;
  root.style.colorScheme = preset.isDark ? "dark" : "light";
}

export function readCssVar(name: string, fallback: string): string {
  if (typeof document === "undefined" || typeof window === "undefined") {
    return fallback;
  }
  const val = window.getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  return val || fallback;
}

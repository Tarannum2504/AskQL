import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  applyThemePreferences,
  getDefaultThemePreferences,
  loadThemePreferences,
  saveThemePreferences,
  THEME_STORAGE_KEY,
} from "./applyTheme";
import { ACCENT_SWATCHES, THEMES } from "./themes";

function relativeLuminance(hex: string): number {
  const clean = hex.replace("#", "");
  const r = parseInt(clean.slice(0, 2), 16) / 255;
  const g = parseInt(clean.slice(2, 4), 16) / 255;
  const b = parseInt(clean.slice(4, 6), 16) / 255;
  const toLinear = (c: number) =>
    c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
  return 0.2126 * toLinear(r) + 0.7152 * toLinear(g) + 0.0722 * toLinear(b);
}

function contrastRatio(fgHex: string, bgHex: string): number {
  const l1 = relativeLuminance(fgHex);
  const l2 = relativeLuminance(bgHex);
  const lighter = Math.max(l1, l2);
  const darker = Math.min(l1, l2);
  return (lighter + 0.05) / (darker + 0.05);
}

describe("Theme system", () => {
  beforeEach(() => {
    window.localStorage.clear();
    document.documentElement.removeAttribute("data-theme");
    document.documentElement.style.cssText = "";
  });

  it("defaults to Daylight regardless of prefers-color-scheme", () => {
    vi.stubGlobal(
      "matchMedia",
      vi.fn().mockReturnValue({
        matches: true,
        media: "(prefers-color-scheme: dark)",
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
      })
    );
    expect(getDefaultThemePreferences().presetId).toBe("daylight");
    expect(loadThemePreferences().presetId).toBe("daylight");
    vi.unstubAllGlobals();
  });

  it("places blue and amber swatches first", () => {
    expect(ACCENT_SWATCHES[0].value.toUpperCase()).toBe("#00758F");
    expect(ACCENT_SWATCHES[1].value.toUpperCase()).toBe("#F29111");
  });

  it("applies preset CSS variables to documentElement", () => {
    const ocean = THEMES.find((t) => t.id === "ocean")!;
    applyThemePreferences({
      presetId: "ocean",
      accentOverride: "#ff00aa",
      density: "compact",
    });

    const root = document.documentElement;
    expect(root.dataset.theme).toBe("ocean");
    expect(root.dataset.density).toBe("compact");
    expect(root.style.getPropertyValue("--bg")).toBe(ocean.tokens["--bg"]);
    expect(root.style.getPropertyValue("--accent")).toBe("#ff00aa");
    expect(root.style.getPropertyValue("--control-height")).toBe("32px");
  });

  it("persists and loads theme preferences from localStorage", () => {
    saveThemePreferences({
      presetId: "midnight",
      accentOverride: "#F29111",
      density: "compact",
    });

    const loaded = loadThemePreferences();
    expect(loaded).toEqual({
      presetId: "midnight",
      accentOverride: "#F29111",
      density: "compact",
    });
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toContain("midnight");
  });

  it("handles localStorage errors gracefully", () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("SecurityError");
    });
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("QuotaExceededError");
    });

    expect(() =>
      saveThemePreferences({ presetId: "daylight", accentOverride: null, density: "comfortable" })
    ).not.toThrow();
    const loaded = loadThemePreferences();
    expect(loaded.presetId).toBe("daylight");
    expect(loaded.density).toBe("comfortable");
    vi.restoreAllMocks();
  });

  it("meets WCAG AA contrast (>= 4.5) for all presets", () => {
    const failures: string[] = [];

    for (const preset of THEMES) {
      const t = preset.tokens;
      const checks: [string, string, string][] = [
        ["text on bg", t["--text"], t["--bg"]],
        ["text on surface", t["--text"], t["--bg-elevated"]],
        ["on-primary on primary", t["--primary-contrast"], t["--primary"]],
        ["on-accent on accent", t["--accent-contrast"], t["--accent"]],
        ["muted on surface", t["--text-muted"], t["--bg-elevated"]],
      ];

      for (const [label, fg, bg] of checks) {
        const ratio = contrastRatio(fg, bg);
        if (ratio < 4.5) {
          failures.push(`${preset.id} (${label}: ${fg} on ${bg} = ${ratio.toFixed(2)})`);
        }
      }
    }

    if (failures.length > 0) {
      console.error("WCAG contrast failures:", failures);
    }
    expect(failures).toEqual([]);
  });
});

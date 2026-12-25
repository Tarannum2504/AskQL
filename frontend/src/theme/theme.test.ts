import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  applyThemePreferences,
  loadThemePreferences,
  saveThemePreferences,
  THEME_STORAGE_KEY,
} from "./applyTheme";
import { THEMES } from "./themes";

describe("Theme system", () => {
  beforeEach(() => {
    window.localStorage.clear();
    document.documentElement.removeAttribute("data-theme");
    document.documentElement.style.cssText = "";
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
      presetId: "sunset",
      accentOverride: "#10b981",
      density: "compact",
    });

    const loaded = loadThemePreferences();
    expect(loaded).toEqual({
      presetId: "sunset",
      accentOverride: "#10b981",
      density: "compact",
    });
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toContain("sunset");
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
    expect(loaded.density).toBe("comfortable");
    vi.restoreAllMocks();
  });
});

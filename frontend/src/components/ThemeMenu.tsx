import { useEffect, useRef, useState } from "react";
import { ACCENT_SWATCHES, DensityMode, THEMES } from "../theme/themes";
import { ThemePreferences } from "../theme/applyTheme";

interface ThemeMenuProps {
  prefs: ThemePreferences;
  onChange: (next: ThemePreferences) => void;
  onReset: () => void;
}

export function ThemeMenu({ prefs, onChange, onReset }: ThemeMenuProps) {
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    const onClickOutside = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    window.addEventListener("mousedown", onClickOutside);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("mousedown", onClickOutside);
    };
  }, [open]);

  const activePreset = THEMES.find((t) => t.id === prefs.presetId) ?? THEMES[0];
  const currentAccent = prefs.accentOverride ?? activePreset.tokens["--primary"] ?? "#00758F";

  return (
    <div ref={containerRef} style={{ position: "relative" }}>
      <button
        type="button"
        className="btn"
        aria-haspopup="true"
        aria-expanded={open}
        aria-label="Theme settings"
        onClick={() => setOpen((v) => !v)}
      >
        Theme: {activePreset.name}
      </button>

      {open && (
        <div className="theme-popover" role="dialog" aria-label="Theme customization">
          <div>
            <span className="theme-section-label">Preset</span>
            <div className="preset-grid">
              {THEMES.map((theme) => (
                <button
                  key={theme.id}
                  type="button"
                  className={`preset-btn ${prefs.presetId === theme.id ? "active" : ""}`}
                  aria-pressed={prefs.presetId === theme.id}
                  onClick={() =>
                    onChange({
                      ...prefs,
                      presetId: theme.id,
                      accentOverride: null,
                    })
                  }
                >
                  {theme.name}
                </button>
              ))}
            </div>
          </div>

          <div>
            <span className="theme-section-label">Accent color</span>
            <div className="swatch-row">
              {ACCENT_SWATCHES.map((swatch) => (
                <button
                  key={swatch.value}
                  type="button"
                  className={`swatch-btn ${
                    currentAccent.toLowerCase() === swatch.value.toLowerCase() ? "active" : ""
                  }`}
                  style={{ backgroundColor: swatch.value }}
                  aria-label={`Accent ${swatch.label}`}
                  title={swatch.label}
                  onClick={() => onChange({ ...prefs, accentOverride: swatch.value })}
                />
              ))}
              <input
                type="color"
                className="color-picker"
                aria-label="Custom accent color"
                value={currentAccent}
                onChange={(e) => onChange({ ...prefs, accentOverride: e.target.value })}
              />
            </div>
          </div>

          <div>
            <span className="theme-section-label">Density</span>
            <div className="density-row">
              {(["comfortable", "compact"] as DensityMode[]).map((mode) => (
                <button
                  key={mode}
                  type="button"
                  className={`btn btn-sm ${prefs.density === mode ? "btn-primary" : ""}`}
                  aria-pressed={prefs.density === mode}
                  onClick={() => onChange({ ...prefs, density: mode })}
                >
                  {mode === "comfortable" ? "Comfortable" : "Compact"}
                </button>
              ))}
            </div>
          </div>

          <button type="button" className="btn btn-sm" onClick={onReset}>
            Reset theme
          </button>
        </div>
      )}
    </div>
  );
}

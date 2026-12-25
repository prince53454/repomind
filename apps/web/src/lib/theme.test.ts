import { describe, expect, it } from "vitest";

import { DEFAULT_THEME, isTheme, resolveTheme, themeInitScript } from "./theme";

describe("theme helpers", () => {
  it("recognizes supported theme values", () => {
    expect(isTheme("light")).toBe(true);
    expect(isTheme("dark")).toBe(true);
    expect(isTheme("system")).toBe(true);
    expect(isTheme("sepia")).toBe(false);
    expect(isTheme(null)).toBe(false);
  });

  it("resolves explicit themes and follows the system for system mode", () => {
    expect(resolveTheme("dark", "light")).toBe("dark");
    expect(resolveTheme("light", "dark")).toBe("light");
    expect(resolveTheme("system", "light")).toBe("light");
    expect(resolveTheme("system", "dark")).toBe("dark");
  });

  it("defaults to dark and embeds the storage key in the init script", () => {
    expect(DEFAULT_THEME).toBe("dark");
    expect(themeInitScript).toContain("repomind-theme");
  });
});

import { devicePrefers } from "../test/device";
import { THEME_STORAGE_KEY, applyTheme, chooseTheme, readStoredTheme, resolveTheme, startTheme } from "./theme";

// The pre-paint script, read as text: Vite hands the file over as a string, so the test needs no
// filesystem of its own.
import prePaintScript from "../../public/theme-init.js?raw";

describe("resolving the theme", () => {
  it("follows the device when the member has never chosen", () => {
    expect(resolveTheme(null, false)).toBe("dark");
    expect(resolveTheme(null, true)).toBe("light");
  });

  it("lets a member's own choice win over the device", () => {
    expect(resolveTheme("dark", true)).toBe("dark");
    expect(resolveTheme("light", false)).toBe("light");
  });

  it("ignores a value it did not write", () => {
    expect(resolveTheme("midnight", false)).toBe("dark");
    expect(resolveTheme("", true)).toBe("light");
  });

  it("applies the theme as the document's own attribute, which every token reads", () => {
    const root = document.documentElement;
    applyTheme(root, "light");
    expect(root.getAttribute("data-theme")).toBe("light");
    applyTheme(root, "dark");
    expect(root.getAttribute("data-theme")).toBe("dark");
  });
});

describe("the theme of a page", () => {
  it("starts from the device and follows the device while no choice is stored", () => {
    startTheme();
    expect(document.documentElement.getAttribute("data-theme")).toBe("dark");
    devicePrefers("light");
    expect(document.documentElement.getAttribute("data-theme")).toBe("light");
  });

  it("keeps a member's choice when the device changes afterwards", () => {
    startTheme();
    chooseTheme("dark");
    expect(document.documentElement.getAttribute("data-theme")).toBe("dark");
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe("dark");
    devicePrefers("light");
    expect(document.documentElement.getAttribute("data-theme")).toBe("dark");
  });

  it("reads back only a choice it wrote", () => {
    expect(readStoredTheme(window.localStorage)).toBeNull();
    window.localStorage.setItem(THEME_STORAGE_KEY, "light");
    expect(readStoredTheme(window.localStorage)).toBe("light");
    window.localStorage.setItem(THEME_STORAGE_KEY, "sepia");
    expect(readStoredTheme(window.localStorage)).toBeNull();
  });

  it("stops listening when the page unmounts", () => {
    const stop = startTheme();
    stop();
    devicePrefers("light");
    expect(document.documentElement.getAttribute("data-theme")).toBe("dark");
  });
});

describe("the pre-paint script", () => {
  // The theme is applied by two pieces of code: this module, and the plain script in front of the
  // application that runs before the first frame so nothing flashes the wrong theme
  // (docs/mocks/phase-00-foundation/README.md). They must agree, or a member with a light device
  // sees the page change under them.
  const script = prePaintScript;

  it("reads the same storage key", () => {
    expect(script).toContain(THEME_STORAGE_KEY);
  });

  it("asks the same question of the device", () => {
    expect(script).toContain("(prefers-color-scheme: light)");
  });

  it("is a file rather than an inline script, so the policy of OPS-R39 can stay strict", () => {
    expect(script).not.toContain("<script");
  });
});

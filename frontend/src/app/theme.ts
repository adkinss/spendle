/**
 * Which theme the page is in (`SPD-R35`).
 *
 * Dark is the theme Spendle is designed in and ships first; the device's own preference is honoured
 * until a member chooses, and a member's choice is remembered and is never overruled by the device
 * afterwards. The choice is applied as `data-theme` on the document element, which is what every
 * token in `tokens.css` keys off, so no screen has to know about it.
 *
 * The theme is applied twice: once by `public/theme-init.js`, before the first frame, so there is no
 * flash of the wrong one, and once here, so the member's own control works. `theme.test.ts` holds the
 * two to the same storage key and the same device question.
 */

export type Theme = "dark" | "light";

export const THEME_STORAGE_KEY = "spendle-theme";

const LIGHT_QUERY = "(prefers-color-scheme: light)";

/** The member's stored choice, or null when they have never made one or storage is not readable. */
export function readStoredTheme(storage: Pick<Storage, "getItem">): Theme | null {
  try {
    const stored = storage.getItem(THEME_STORAGE_KEY);
    return stored === "dark" || stored === "light" ? stored : null;
  } catch {
    return null; // storage is blocked: the device decides
  }
}

/** Which theme to show: a member's choice first, then the device, then dark. */
export function resolveTheme(stored: string | null, devicePrefersLight: boolean): Theme {
  if (stored === "dark" || stored === "light") {
    return stored;
  }
  return devicePrefersLight ? "light" : "dark";
}

/** Apply a theme where the tokens read it. */
export function applyTheme(root: HTMLElement, theme: Theme): void {
  root.setAttribute("data-theme", theme);
}

/**
 * Start following the theme, and answer the function that stops following it.
 *
 * While no choice is stored the device is followed as it changes; once the member chooses, their
 * choice stands still. The listener is removed by the returned function.
 */
export function startTheme(): () => void {
  const root = document.documentElement;
  const device = window.matchMedia(LIGHT_QUERY);

  function apply(): void {
    const stored = readStoredTheme(window.localStorage);
    applyTheme(root, resolveTheme(stored, device.matches));
  }

  function onDeviceChange(): void {
    if (readStoredTheme(window.localStorage) === null) {
      apply();
    }
  }

  apply();
  device.addEventListener("change", onDeviceChange);
  return () => device.removeEventListener("change", onDeviceChange);
}

/** Remember the member's choice and show it at once. */
export function chooseTheme(theme: Theme): void {
  try {
    window.localStorage.setItem(THEME_STORAGE_KEY, theme);
  } catch {
    // storage is blocked: the choice holds for this page and is forgotten on the next one
  }
  applyTheme(document.documentElement, theme);
}

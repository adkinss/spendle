/**
 * The device's own colour-scheme preference, under a test's control.
 *
 * jsdom reports no match for every media query and never fires a change event, so a test that cares
 * which theme the device asks for sets it here. Nothing of ours is doubled: this stands where the
 * browser stands, and the code under test reads `matchMedia` exactly as it does in a real browser.
 */
type ChangeListener = (event: MediaQueryListEvent) => void;

const LIGHT_QUERY = "(prefers-color-scheme: light)";

let devicePrefersLight = false;
let listeners: ChangeListener[] = [];

function mediaQueryList(query: string): MediaQueryList {
  return {
    // `matches` is read fresh every time, as a real MediaQueryList does, so code that captured the
    // list when the page loaded still sees the device change.
    get matches(): boolean {
      return query === LIGHT_QUERY ? devicePrefersLight : !devicePrefersLight;
    },
    media: query,
    onchange: null,
    addEventListener: (_type: string, listener: ChangeListener) => {
      listeners.push(listener);
    },
    removeEventListener: (_type: string, listener: ChangeListener) => {
      listeners = listeners.filter((each) => each !== listener);
    },
    addListener: (listener: ChangeListener) => {
      listeners.push(listener);
    },
    removeListener: (listener: ChangeListener) => {
      listeners = listeners.filter((each) => each !== listener);
    },
    dispatchEvent: () => true,
  } as unknown as MediaQueryList;
}

/** Point the device at the light theme or the dark one, and tell whoever is listening. */
export function devicePrefers(theme: "light" | "dark"): void {
  devicePrefersLight = theme === "light";
  const event = { matches: devicePrefersLight, media: LIGHT_QUERY } as MediaQueryListEvent;
  for (const listener of listeners) {
    listener(event);
  }
}

/** Put the device back to its default, which is a dark preference. */
export function resetDevice(): void {
  devicePrefersLight = false;
  listeners = [];
  window.matchMedia = mediaQueryList as typeof window.matchMedia;
  document.documentElement.removeAttribute("data-theme");
}

/** A window whose stored preference is empty, so a test starts where a first visit starts. */
export function forgetStoredTheme(key: string): void {
  window.localStorage.removeItem(key);
}

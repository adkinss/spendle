/**
 * Reading the session's own token out of the cookie that carries it (`IDN-R41`).
 *
 * A write has to repeat the session's per-session token in a header, and the session cookie of
 * `IDN-R39` is `HttpOnly`, so JavaScript never sees it. The token is therefore handed out a second
 * time in a readable cookie — `spendle_csrf` — and this is where the browser's own `document.cookie`
 * is turned into the value the header needs. Reading the cookie is what makes a reloaded tab, or a
 * second tab on the same session, able to write at all: nothing else in the page outlives a refresh.
 */

export const CSRF_COOKIE = "spendle_csrf";
export const CSRF_HEADER = "X-CSRF-Token";

/** The session's token in a cookie string, or `null` when there is none. */
export function csrfTokenFrom(cookies: string): string | null {
  for (const part of cookies.split(";")) {
    const entry = part.trim();
    const equals = entry.indexOf("=");
    if (equals === -1 || entry.slice(0, equals) !== CSRF_COOKIE) {
      continue;
    }
    const value = entry.slice(equals + 1);
    return value === "" ? null : value;
  }
  return null;
}

/** The session's token as this page holds it, which is `null` before a member has signed in. */
export function csrfToken(): string | null {
  return csrfTokenFrom(document.cookie);
}

/** The header a write must carry, or none when this page has no token. */
export function csrfHeaders(token: string | null = csrfToken()): Record<string, string> {
  return token === null ? {} : { [CSRF_HEADER]: token };
}

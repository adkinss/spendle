/**
 * The page a member asked for, remembered across a sign-in (`IDN-R58`).
 *
 * When the application is about to show the sign-in page in place of another page, it remembers that
 * page so that a successful sign-in returns the member to it. The page rides in the sign-in address as
 * `?next=`, which is why it survives a reload — router state would not — and it is checked twice, once
 * when it is written and once when it is read, because the address a member arrives at is not
 * necessarily one this application wrote.
 *
 * **Only a path of this application may be remembered.** An absolute URL, an address on another host,
 * a scheme, a backslash a browser might read as a separator, and the application's own pages before
 * sign-in are all refused; a member asking for one of those lands on the Dashboard, because a crafted
 * link must not decide where a signed-in member is sent.
 */

/** Where a member lands when there is no page to return to. */
export const DASHBOARD = "/";
/** The sign-in page's own address. */
export const SIGN_IN = "/sign-in";
/** The query parameter a remembered page rides in. */
export const NEXT = "next";

/** The application's own pages before sign-in: returning to one would be a loop, not a page. */
const BEFORE_SIGN_IN = ["/sign-in", "/setup"];
/** The one-time links, which belong to a link in an invitation or a reset rather than to a place. */
const ONE_TIME_LINKS = ["/invite/", "/reset/"];

/**
 * The path an address names, or `null` when it is not a relative address on this host at all.
 *
 * The checks before parsing are the ones that matter: `//evil.com` is a host to a browser even though
 * it begins with a slash, and a backslash is read as a separator by more than one of them, so both are
 * refused before anything else looks at the value.
 */
function thePath(value: string): string | null {
  if (value === "" || !value.startsWith("/") || value.startsWith("//") || value.includes("\\")) {
    return null;
  }
  let path: string;
  try {
    // The base is never used: a value that needed it was refused above, and the one below keeps a
    // parser rather than string slicing deciding where the path ends.
    path = new URL(value, "http://spendle.invalid").pathname;
  } catch {
    return null;
  }
  return path.length > 1 && path.endsWith("/") ? path.slice(0, -1) : path;
}

/** Whether this address is a page of this application that a member may be returned to. */
export function isReturnable(value: string): boolean {
  const path = thePath(value);
  if (path === null) {
    return false;
  }
  if (BEFORE_SIGN_IN.includes(path)) {
    return false;
  }
  return !ONE_TIME_LINKS.some((prefix) => path.startsWith(prefix));
}

/** The page a member asked for, read out of an address's query, or `null` when there is not one. */
export function rememberedFrom(search: string): string | null {
  const asked = new URLSearchParams(search).get(NEXT);
  return asked !== null && isReturnable(asked) ? asked : null;
}

/** The sign-in address that remembers a page, or the bare one when there is nothing to remember. */
export function signInHref(askedFor: string): string {
  if (!isReturnable(askedFor)) {
    return SIGN_IN;
  }
  return `${SIGN_IN}?${NEXT}=${encodeURIComponent(askedFor)}`;
}

/** Where signing in leaves the member: the remembered page, or the Dashboard. */
export function landingAfterSignIn(search: string): string {
  return rememberedFrom(search) ?? DASHBOARD;
}

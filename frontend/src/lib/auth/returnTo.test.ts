/**
 * The page a member asked for, remembered across a sign-in (`IDN-R58`).
 *
 * What this file proves is the half of the rule that no screen test can: that the address carried
 * through the sign-in page is a path of *this* application and nothing else. A crafted link must not
 * be able to choose where a signed-in member is put down, and the awkward values — a protocol-relative
 * address, an absolute URL, a scheme, a backslash that a browser might read as another host, and the
 * application's own pages before sign-in — are the whole of the test.
 *
 * The module is under test here rather than the gate, because the guard is the part that has to be
 * right on its own: the gate decides *which* page to remember, and this decides whether a page may be
 * remembered at all.
 */
import { describe, expect, it } from "vitest";

import {
  DASHBOARD,
  isReturnable,
  landingAfterSignIn,
  rememberedFrom,
  signInHref,
} from "./returnTo";

describe("the page a member asked for", () => {
  it("IDN-S52 refuses every address that is not a path of this application", () => {
    // The dangerous ones: an address another host would be reached at. A browser reads `//evil.com`
    // as a host, and reads a backslash as a separator, so neither may pass.
    for (const refused of [
      "",
      "//evil.com",
      "//evil.com/insights",
      "https://evil.com",
      "http://evil.com/insights",
      "javascript:alert(1)",
      "evil.com",
      "/\\evil.com",
      "\\\\evil.com",
    ]) {
      expect(isReturnable(refused), `${refused} must not be remembered`).toBe(false);
    }

    // And the application's own pages before sign-in, which returning to would be a loop.
    for (const refused of ["/sign-in", "/sign-in/", "/sign-in?next=/insights", "/setup", "/setup/", "/invite/abc", "/reset/abc"]) {
      expect(isReturnable(refused), `${refused} must not be remembered`).toBe(false);
    }
  });

  it("IDN-S52 keeps a path of this application, with its query and its fragment", () => {
    for (const kept of [
      "/",
      "/insights",
      "/insights?month=2026-11",
      "/insights#top",
      "/settings/profile",
      "/transactions?page=2&size=20",
    ]) {
      expect(isReturnable(kept), `${kept} must be remembered`).toBe(true);
    }
  });

  it("IDN-S58 carries the page in the sign-in address, and only when it may be carried", () => {
    expect(signInHref("/insights?month=2026-11")).toBe(
      "/sign-in?next=%2Finsights%3Fmonth%3D2026-11",
    );
    // Nothing to remember, or nothing that may be: the sign-in address is bare, so the member lands
    // on the Dashboard after signing in.
    expect(signInHref("https://evil.com")).toBe("/sign-in");
    expect(signInHref("/sign-in")).toBe("/sign-in");
    expect(signInHref("")).toBe("/sign-in");
  });

  it("IDN-S51 lands the member on the remembered page, or the Dashboard when there is none", () => {
    expect(landingAfterSignIn("?next=%2Finsights")).toBe("/insights");
    expect(landingAfterSignIn("?next=%2Finsights%3Fmonth%3D2026-11")).toBe(
      "/insights?month=2026-11",
    );
    expect(landingAfterSignIn("")).toBe(DASHBOARD);
    expect(landingAfterSignIn("?next=")).toBe(DASHBOARD);
    // A remembered address that is not a path of this application is discarded, not followed.
    expect(landingAfterSignIn("?next=https%3A%2F%2Fevil.com")).toBe(DASHBOARD);
    expect(landingAfterSignIn("?next=%2F%2Fevil.com")).toBe(DASHBOARD);
    expect(landingAfterSignIn("?next=%2Fsign-in")).toBe(DASHBOARD);
  });

  it("IDN-S50 reads the remembered page out of an address, and nothing when there is none", () => {
    expect(rememberedFrom("?next=%2Finsights")).toBe("/insights");
    expect(rememberedFrom("")).toBeNull();
    expect(rememberedFrom("?other=1")).toBeNull();
    expect(rememberedFrom("?next=%2Fsetup")).toBeNull();
  });
});

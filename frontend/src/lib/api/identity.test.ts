/**
 * The identity area's calls, and the token a write carries.
 *
 * What is proved here is our own behaviour rather than the API's: the path and the method of each
 * call, the body a write sends, and which requests carry the session's own token and which cannot —
 * sign-in, joining a household and the ask a member makes when they cannot sign in happen before
 * there is a session to have a token from (`IDN-R41`). `fetch` is stubbed with a real `Response`, as
 * `client.test.ts` does, so the code under test reads an answer exactly as it does in a browser.
 */
import { CSRF_COOKIE, csrfHeaders, csrfToken, csrfTokenFrom } from "./csrf";
import {
  acceptInvitation,
  changeMemberRole,
  readAudit,
  readMe,
  readSetupPage,
  setPasswordFromReset,
  signOut,
} from "./identity";

function respond(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

const fetchMock = vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>();

beforeEach(() => {
  fetchMock.mockReset();
  fetchMock.mockImplementation(() => Promise.resolve(respond({})));
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  vi.unstubAllGlobals();
  document.cookie = `${CSRF_COOKIE}=; path=/; max-age=0`;
});

/** The call `index` was made with, which is one call per test unless a test says otherwise. */
function call(index = 0): [string, RequestInit] {
  const made = fetchMock.mock.calls[index];
  if (made === undefined) {
    throw new Error(`no call was made at ${String(index)}`);
  }
  return [String(made[0]), made[1] ?? {}];
}

function headerOf(init: RequestInit, name: string): string | null {
  return new Headers(init.headers).get(name);
}

function bodyOf(init: RequestInit): unknown {
  return JSON.parse(String(init.body)) as unknown;
}

describe("the session's own token", () => {
  it("is read out of the readable cookie, whichever cookies come with it", () => {
    expect(csrfTokenFrom(`theme=dark; ${CSRF_COOKIE}=abc123; other=1`)).toBe("abc123");
    expect(csrfTokenFrom("theme=dark")).toBeNull();
    expect(csrfTokenFrom(`${CSRF_COOKIE}=`)).toBeNull();
    expect(csrfTokenFrom("")).toBeNull();
  });

  it("is what the page sends, and nothing is sent when the page holds none", () => {
    document.cookie = `${CSRF_COOKIE}=from-the-cookie; path=/`;
    expect(csrfToken()).toBe("from-the-cookie");
    expect(csrfHeaders()).toEqual({ "X-CSRF-Token": "from-the-cookie" });
    expect(csrfHeaders(null)).toEqual({});
  });
});

describe("the identity client", () => {
  it("reads what a screen is told before it is signed in, with no token and no body", async () => {
    await readSetupPage();
    const [url, init] = call();
    expect(url).toBe("/api/setup");
    expect(init.method ?? "GET").toBe("GET");
    expect(headerOf(init, "X-CSRF-Token")).toBeNull();
    expect(init.body).toBeUndefined();
  });

  it("sends a write's own body and the session's token in the header of IDN-R41", async () => {
    await changeMemberRole("m-1", "OWNER", "the-session-token");
    const [url, init] = call();
    expect(url).toBe("/api/members/m-1/role");
    expect(init.method).toBe("PATCH");
    expect(headerOf(init, "X-CSRF-Token")).toBe("the-session-token");
    expect(headerOf(init, "content-type")).toBe("application/json");
    expect(bodyOf(init)).toEqual({ role: "OWNER" });
  });

  it("takes the token from the cookie when the caller does not name one", async () => {
    document.cookie = `${CSRF_COOKIE}=from-the-cookie; path=/`;
    await signOut();
    const [url, init] = call();
    expect(url).toBe("/api/sign-out");
    expect(init.method).toBe("POST");
    expect(headerOf(init, "X-CSRF-Token")).toBe("from-the-cookie");
  });

  it("leaves the token out where no session exists to have one", async () => {
    document.cookie = `${CSRF_COOKIE}=a-stale-token; path=/`;
    await acceptInvitation("link-token", {
      display_name: "Alex",
      login_name: "alex",
      password: "twelve-chars",
    });
    const [url, init] = call();
    expect(url).toBe("/api/invite-links/link-token/accept");
    expect(headerOf(init, "X-CSRF-Token")).toBeNull();
    expect(bodyOf(init)).toEqual({
      display_name: "Alex",
      login_name: "alex",
      password: "twelve-chars",
    });

    await setPasswordFromReset("reset-token", "a-brand-new-passphrase");
    const [resetUrl, resetInit] = call(1);
    expect(resetUrl).toBe("/api/reset-links/reset-token");
    expect(headerOf(resetInit, "X-CSRF-Token")).toBeNull();
    expect(bodyOf(resetInit)).toEqual({ new_password: "a-brand-new-passphrase" });
  });

  it("escapes a token that carries a character an address cannot", async () => {
    await acceptInvitation("a/b c", {
      display_name: "Alex",
      login_name: "alex",
      password: "twelve-chars",
    });
    expect(call()[0]).toBe("/api/invite-links/a%2Fb%20c/accept");
  });

  it("reads a plain path for a read, and names the trail's filters and its window", async () => {
    await readMe();
    expect(call()[0]).toBe("/api/me");

    // `OPS-R36`: the window is the caller's, and the route requires one — so the module always sends
    // it, and the filters travel beside it.
    await readAudit({ limit: 20, offset: 0 });
    expect(call(1)[0]).toBe("/api/audit?limit=20&offset=0");

    await readAudit({ kind: "role_change", member: "m-1", limit: 20, offset: 0 });
    expect(call(2)[0]).toBe("/api/audit?limit=20&offset=0&kind=role_change&member=m-1");

    await readAudit({ kind: "sign_in_failed", limit: 20, offset: 40 });
    expect(call(3)[0]).toBe("/api/audit?limit=20&offset=40&kind=sign_in_failed");

    // A date is the household's own day and travels as a date rather than as an instant (`SPD-R06`),
    // and a filter left empty is not sent at all.
    await readAudit({ since: "2026-11-01", until: "2026-11-15", kind: "", limit: 20, offset: 0 });
    expect(call(4)[0]).toBe("/api/audit?limit=20&offset=0&since=2026-11-01&until=2026-11-15");
  });
});

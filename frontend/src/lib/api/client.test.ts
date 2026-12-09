import { ApiError, apiRequest } from "./client";

/**
 * The client is the only place the browser talks to the API (`SPD-R27`). What is proved here is our
 * own behaviour: the address it uses, the credentials it sends, the body it reads, and how every kind
 * of failure is turned into one typed error rather than a raw `TypeError` escaping into a screen.
 *
 * `fetch` is stubbed with a real `Response`, so the code under test reads a response exactly as it
 * does in a browser.
 */

function respond(body: BodyInit | null, status = 200): Response {
  return new Response(body, {
    status,
    statusText: status === 200 ? "OK" : "Error",
    headers: { "content-type": "application/json" },
  });
}

const fetchMock = vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>();

beforeEach(() => {
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the API client", () => {
  it("asks the same origin under /api, as a same-origin credentialed request", async () => {
    fetchMock.mockResolvedValue(respond(JSON.stringify({ status: "ok" })));
    const answer = await apiRequest<{ status: string }>("readyz");
    expect(answer).toEqual({ status: "ok" });
    const [url, init] = fetchMock.mock.calls[0] ?? [];
    expect(url).toBe("/api/readyz");
    expect(init?.credentials).toBe("same-origin");
    expect(new Headers(init?.headers).get("accept")).toBe("application/json");
  });

  it("accepts a path that already carries the leading slash, and one that does not", async () => {
    // Each call gets its own response: a body can only be read once, exactly as over the network.
    fetchMock.mockImplementation(() => Promise.resolve(respond(JSON.stringify({}))));
    await apiRequest("accounts");
    await apiRequest("/accounts");
    expect(fetchMock.mock.calls.map(([url]) => url)).toEqual(["/api/accounts", "/api/accounts"]);
  });

  it("reads the error the API answers with, and keeps its status and code", async () => {
    // The API's one shape for every refusal is `{"error": {...}}` (`SpendleError.as_body`); this
    // fixture used to be flat, which is a shape the API never sends.
    fetchMock.mockResolvedValue(
      respond(
        JSON.stringify({ error: { code: "NOT_FOUND", message: "no such account" } }),
        404,
      ),
    );
    const failure = await apiRequest("accounts/9").catch((error: unknown) => error);
    expect(failure).toBeInstanceOf(ApiError);
    const error = failure as ApiError;
    expect(error.status).toBe(404);
    expect(error.code).toBe("NOT_FOUND");
    expect(error.message).toBe("no such account");
    expect(error.kind).toBe("refused");
  });

  it("keeps the form field a refusal names, so a form can mark the field it is about", async () => {
    // `IDN-S05` to `S07`: a value the rules refuse is `422` and names the field it came from, and a
    // form marks that field rather than showing the refusal somewhere general.
    const body = {
      error: {
        code: "invalid_login_name",
        message: "A login name is 3 to 64 characters.",
        field: "login_name",
      },
    };
    fetchMock.mockResolvedValue(respond(JSON.stringify(body), 422));
    const error = (await apiRequest("setup").catch((each: unknown) => each)) as ApiError;
    expect(error).toBeInstanceOf(ApiError);
    expect(error.field).toBe("login_name");
    expect(error.code).toBe("invalid_login_name");
  });

  it("keeps the facts a refusal carries beside its sentence, so a screen can render a moment itself", async () => {
    // `LLM-R10`, `SYN-R22`, `SPD-R05`: a refusal that names a moment — the midnight a day's summaries
    // reset, the hour a sync may be asked for again — carries the instant itself (`as_body`), and a
    // screen renders it in the household's own clock rather than reading a time out of the prose.
    const body = {
      error: {
        code: "daily_limit_reached",
        message: "This household has made its 20 summaries for today.",
        resets_at: "2026-11-16T05:00:00+00:00",
      },
    };
    fetchMock.mockResolvedValue(respond(JSON.stringify(body), 409));
    const error = (await apiRequest("narration").catch((each: unknown) => each)) as ApiError;
    expect(error.facts).toEqual({ resets_at: "2026-11-16T05:00:00+00:00" });
  });

  it("treats a refusal that names no field as belonging to none", async () => {
    const body = { error: { code: "link_refused", message: "This link cannot be used." } };
    fetchMock.mockResolvedValue(respond(JSON.stringify(body), 404));
    const error = (await apiRequest("setup").catch((each: unknown) => each)) as ApiError;
    expect(error.field).toBeNull();
  });

  it("still says something useful when the failure body is not the shape it knows", async () => {
    fetchMock.mockResolvedValue(new Response("<html>502</html>", { status: 502 }));
    const error = (await apiRequest("accounts").catch((each: unknown) => each)) as ApiError;
    expect(error).toBeInstanceOf(ApiError);
    expect(error.status).toBe(502);
    expect(error.code).toBe("HTTP_502");
    expect(error.kind).toBe("refused");
  });

  it("treats an unreachable API as its own kind of failure, never as a raw TypeError", async () => {
    fetchMock.mockRejectedValue(new TypeError("Failed to fetch"));
    const error = (await apiRequest("accounts").catch((each: unknown) => each)) as ApiError;
    expect(error).toBeInstanceOf(ApiError);
    expect(error.kind).toBe("unreachable");
    expect(error.status).toBe(0);
    expect(error.message).toContain("could not be reached");
  });

  it("turns a body that is not JSON at all into a failure rather than a value", async () => {
    fetchMock.mockResolvedValue(
      new Response("not json", { status: 200, headers: { "content-type": "application/json" } }),
    );
    const error = (await apiRequest("accounts").catch((each: unknown) => each)) as ApiError;
    expect(error).toBeInstanceOf(ApiError);
    expect(error.kind).toBe("unreadable");
  });

  it("answers with nothing for a 204, which has no body to read", async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }));
    await expect(apiRequest("accounts/9")).resolves.toBeUndefined();
  });
});

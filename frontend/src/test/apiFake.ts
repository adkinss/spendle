/**
 * The API, answered in the test process.
 *
 * jsdom has no server, so a screen test hands `fetch` a set of canned answers and reads back the
 * calls that were made. The stub answers with real `Response` objects, so the code under test reads
 * an answer exactly as it does in a browser, and a request nobody planned for is refused the way the
 * API would refuse an unknown path rather than silently succeeding — a screen that calls the wrong
 * route fails its test instead of passing by accident.
 */
export type ApiCall = {
  method: string;
  path: string;
  query: URLSearchParams;
  body: unknown;
  headers: Headers;
};

export type Answer = {
  status?: number;
  body?: unknown;
};

export type Reply = Answer | ((call: ApiCall) => Answer);

function readInit(init: RequestInit): Omit<ApiCall, "method" | "path" | "query"> {
  return {
    body: typeof init.body === "string" ? (JSON.parse(init.body) as unknown) : undefined,
    headers: new Headers(init.headers),
  };
}

/** The API in the process: the routes a test names, and every call it made. */
export function stubApi(routes: Record<string, Reply>): { calls: ApiCall[] } {
  const calls: ApiCall[] = [];
  const fetchMock = (
    input: RequestInfo | URL,
    init: RequestInit = {},
  ): Promise<Response> => {
    const address = new URL(String(input), "http://spendle.test");
    const method = init.method ?? "GET";
    const call: ApiCall = {
      method,
      path: address.pathname.replace(/^\/api/, ""),
      query: address.searchParams,
      ...readInit(init),
    };
    calls.push(call);
    const reply = routes[`${method} ${call.path}`] ?? routes[`* ${call.path}`];
    const answer: Answer =
      reply === undefined
        ? {
            status: 404,
            body: { error: { code: "not_found", message: `no stub for ${method} ${call.path}` } },
          }
        : typeof reply === "function"
          ? reply(call)
          : reply;
    return Promise.resolve(
      new Response(answer.body === undefined ? null : JSON.stringify(answer.body), {
        status: answer.status ?? 200,
        headers: { "content-type": "application/json" },
      }),
    );
  };
  vi.stubGlobal("fetch", fetchMock);
  return { calls };
}

/** The one call a screen made to a path, which is how a test says "and then it wrote this". */
export function callsTo(calls: ApiCall[], path: string): ApiCall[] {
  return calls.filter((call) => call.path === path);
}

/**
 * What a refused request means for the member's session (`IDN-R57`).
 *
 * The application makes many requests, and one of them being refused `401` says the session that
 * carried it has ended — but not *which* request was at fault, and a single stray refusal must not
 * sign a member out of a session that is alive. So a `401` does not send anybody anywhere: it asks
 * again for the viewer identity, by making the shell's own read stale, and the answer to *that* is
 * what decides (`IDN-R54`). Every other failure leaves the session alone.
 *
 * The test below drives a real `QueryClient` and reads its query state, so what is proven is the
 * effect on the cache the application really uses rather than a call to a double.
 */
import { QueryClient } from "@tanstack/react-query";
import { describe, expect, it } from "vitest";

import { ApiError } from "../api/client";
import { isSignedOut, onRequestFailed, THE_VIEWER_KEY } from "./refusals";

function aRefusal(status: number, code: string): ApiError {
  return new ApiError("refused", { kind: "refused", status, code });
}

/** A client with a viewer answer already read, the way the application has one while it is in use. */
async function aClientWithTheViewerRead(): Promise<QueryClient> {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  await client.fetchQuery({ queryKey: THE_VIEWER_KEY, queryFn: () => "a member" });
  return client;
}

describe("a refused request", () => {
  it("IDN-S56 reads only a 401 as the session being gone", () => {
    expect(isSignedOut(aRefusal(401, "session_expired"))).toBe(true);
    // 403 is the role being refused (`IDN-R50`), not the session: the member is still signed in.
    expect(isSignedOut(aRefusal(403, "forbidden"))).toBe(false);
    expect(isSignedOut(aRefusal(422, "invalid"))).toBe(false);
    expect(isSignedOut(aRefusal(502, "EXTERNAL"))).toBe(false);
    // An API that did not answer has said nothing about the session.
    expect(
      isSignedOut(new ApiError("not reached", { kind: "unreachable", status: 0, code: "UNREACHABLE" })),
    ).toBe(false);
    expect(isSignedOut(new Error("something else"))).toBe(false);
  });

  it("IDN-S56 asks once more who is signed in when a request is refused 401", async () => {
    const client = await aClientWithTheViewerRead();
    expect(client.getQueryState(THE_VIEWER_KEY)?.isInvalidated).toBe(false);

    onRequestFailed(aRefusal(401, "session_expired"), client);

    // The viewer's answer is now stale, which is what makes the gate ask again before it decides.
    expect(client.getQueryState(THE_VIEWER_KEY)?.isInvalidated).toBe(true);
  });

  it("IDN-S56 leaves the session alone for every failure that is not a 401", async () => {
    for (const failure of [
      aRefusal(403, "forbidden"),
      aRefusal(502, "EXTERNAL"),
      new ApiError("not reached", { kind: "unreachable", status: 0, code: "UNREACHABLE" }),
      new Error("something else"),
    ]) {
      const client = await aClientWithTheViewerRead();
      onRequestFailed(failure, client);
      expect(client.getQueryState(THE_VIEWER_KEY)?.isInvalidated).toBe(false);
    }
  });

  it("IDN-S56 does not ask again because of the viewer's own refusal", async () => {
    // Found while building the gate rather than specified: the viewer's answer *is* the answer, so
    // making it stale because of itself would ask in a circle — a `401`, an invalidate, a refetch, a
    // `401` — for as long as the member stayed on the sign-in page. The key of the request that failed
    // is therefore handed in, and this one is recognised and left alone.
    const client = await aClientWithTheViewerRead();
    onRequestFailed(aRefusal(401, "session_expired"), client, THE_VIEWER_KEY);

    expect(client.getQueryState(THE_VIEWER_KEY)?.isInvalidated).toBe(false);
  });
});

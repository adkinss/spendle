/**
 * What a refused request means for the member's session (`IDN-R57`).
 *
 * The application asks many questions, and one of them being refused `401` says the session that
 * carried it has ended. It does not say *which* request was at fault, and a single stray refusal must
 * not sign a member out of a session that is alive — so a `401` sends nobody anywhere. It makes the
 * viewer's answer stale instead, which is what `SignedInGate` reads, and the answer to *that* second
 * ask is what decides whether the member is taken to the sign-in page (`IDN-R54`).
 *
 * Every other failure leaves the session alone: a `403` is the member's role being refused
 * (`IDN-R50`), and an API that did not answer has said nothing about who is signed in (`IDN-R56`).
 */
import type { QueryClient } from "@tanstack/react-query";

import { ApiError } from "../api/client";

/**
 * The key the viewer identity is read under — the one answer that says who is signed in.
 *
 * It lives here rather than in the hook that reads it, because two places have to agree on it: the
 * hook, which asks, and this module, which is the only thing allowed to make the answer stale.
 * `features/identity/useViewer.ts` imports it so there is one copy.
 */
export const THE_VIEWER_KEY = ["me"] as const;

/** Whether this failure means the request carried no identity, and only that. */
export function isSignedOut(error: unknown): boolean {
  return error instanceof ApiError && error.status === 401;
}

/** `IDN-R57`: ask again who is signed in, when a *different* request was refused for want of a session. */
export function onRequestFailed(
  error: unknown,
  client: Pick<QueryClient, "invalidateQueries">,
  failedKey?: readonly unknown[],
): void {
  if (!isSignedOut(error)) {
    return;
  }
  // The viewer's own refusal is the answer to "who is signed in?", not a hint that the answer is
  // stale. Asking again because of it would be asking in a circle: the second answer would be the
  // same, and it would ask again, for as long as the member stayed on the page (`IDN-R54`).
  if (failedKey !== undefined && failedKey[0] === THE_VIEWER_KEY[0]) {
    return;
  }
  void client.invalidateQueries({ queryKey: THE_VIEWER_KEY });
}

/**
 * The Plaid calls, one function per route of `016-plaid.md` section 3 (`PLD-R01`, `R05`, `R07`, `R08`).
 *
 * Every screen reads and writes through this module, as `connections.ts`'s rule says. Three secrets
 * cross it and only one way: the client ID and secret a member types (`PLD-R01`), the public token Link
 * hands back (`PLD-R07`), and the link token the server hands out (`PLD-R02`'s one exception). No
 * function here reads the secret back, because no response carries it.
 */
import { apiRequest } from "./client";
import type { MadeConnectionFacts } from "./connections";
import { csrfHeaders } from "./csrf";

/** `PLD-R21`: what Spendle holds about the household's keys, and nothing more. */
export type PlaidKeysFacts = {
  held: boolean;
  client_id_ends_in?: string | null;
  checked_at?: string | null;
  checked_by?: string | null;
};

export type PlaidKeysAnswer = { keys: PlaidKeysFacts };

export type LinkTokenFacts = { link_token: string };

/** `PLD-R07`: what Link's success sends, and the institution's name for the connection's default name. */
export type LinkSuccessSubmission = {
  public_token: string;
  institution_name?: string;
};

function write(method: string, body?: unknown, token?: string | null): RequestInit {
  const headers = new Headers(csrfHeaders(token === undefined ? undefined : token));
  if (body !== undefined) {
    headers.set("content-type", "application/json");
  }
  return { method, headers, ...(body === undefined ? {} : { body: JSON.stringify(body) }) };
}

export const readPlaidKeys = (): Promise<PlaidKeysAnswer> => apiRequest("plaid/keys");

export const enterPlaidKeys = (
  submission: { client_id: string; secret: string },
  token?: string | null,
): Promise<PlaidKeysAnswer> => apiRequest("plaid/keys", write("PUT", submission, token));

/** `PLD-R05`: *Connect a bank* asks for one link token, and only then is Link's script loaded. */
export const askForLinkToken = (token?: string | null): Promise<LinkTokenFacts> =>
  apiRequest("plaid/link-token", write("POST", undefined, token));

export const connectABank = (
  submission: LinkSuccessSubmission,
  token?: string | null,
): Promise<MadeConnectionFacts> =>
  apiRequest("plaid/connections", write("POST", submission, token));

/** `PLD-R08`: a link token in update mode, for the connection's own Item. */
export const askForUpdateLinkToken = (
  connectionId: string,
  token?: string | null,
): Promise<LinkTokenFacts> =>
  apiRequest(
    `plaid/connections/${encodeURIComponent(connectionId)}/link-token`,
    write("POST", undefined, token),
  );

/** `PLD-R08`: update mode's success, which returns the connection to `ACTIVE`. */
export const reconnectWithPlaid = (
  connectionId: string,
  token?: string | null,
): Promise<MadeConnectionFacts> =>
  apiRequest(
    `plaid/connections/${encodeURIComponent(connectionId)}/reconnect`,
    write("POST", undefined, token),
  );

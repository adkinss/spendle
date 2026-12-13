/**
 * The sync area's calls, one function per route of `003-simplefin.md`.
 *
 * Every screen reads and writes through this module and never through `fetch`, so the shape of an
 * answer is named once and a screen cannot invent a path — `lib/api/identity.ts`'s rule, applied to
 * the connection area. Reads carry nothing; every write repeats the session's token in the header of
 * `IDN-R41`, which it takes from the readable cookie the API hands out (`lib/api/csrf.ts`).
 *
 * The secrets that cross this module cross in one direction only: the setup token a member pastes, and
 * the client ID and secret of a PayPal connection by sync (`PPL-R02`, `PPL-R05`). There is no function
 * here that reads a credential back, because no response carries one (`SYN-R11`). What a response says
 * about a connection is `SYN-R07`'s facts and the state's own sentence (`SYN-R30`), which is why the
 * screen prints `state_text` rather than writing a sentence of its own.
 */
import { apiRequest } from "./client";
import { csrfHeaders } from "./csrf";

/** `SYN-R29`: the five states a connection may be in, and no sixth. */
export type ConnectionState =
  | "ACTIVE"
  | "NEEDS_ATTENTION"
  | "PAYMENT_DUE"
  | "NEEDS_REATTACH"
  | "DISCONNECTED";

/** What one attempt at the bank came to, which is what moves a state (`SYN-R32`, `R33`, `R42`). */
export type AttemptOutcome =
  | "SUCCEEDED"
  | "PAYMENT_REQUIRED"
  | "CREDENTIAL_REFUSED"
  | "REFUSED"
  | "UNAVAILABLE"
  | "UNREADABLE"
  | "REPORTED_AN_ERROR"
  // `PPL-R18`: the one outcome PayPal's own reading of a status adds — a `403 NOT_AUTHORIZED` is
  // the app not being allowed to search transactions, which is neither a refused credential nor a
  // status Spendle cannot name.
  | "NOT_AUTHORIZED";

/** `SYN-R15`, `SYN-R16`: what an Owner has decided about a reported account. */
export type MappingState = "UNMAPPED" | "MAPPED" | "IGNORED";

/** `SYN-R53`: the services a connection may be made with, as the server names them. */
export type ServiceCode = "SIMPLEFIN" | "PAYPAL";

/**
 * `SYN-R58`: the way a connection reads, set when it is made and never changed afterwards.
 *
 * It is a fact of the row rather than of the service, because one service may offer both ways
 * (`PPL-R01`): the way decides which act a row's third button is (`SYN-R54`) and whether the connection
 * holds a credential at all.
 */
export type ConnectionWay = "SYNC" | "FILE";

export type ConnectionFacts = {
  id: string;
  name: string;
  /** `SYN-R53`: the service the connection was made with, set once and never changed. */
  service: ServiceCode;
  /** `SYN-R58`: how it reads, which is what tells one row's third act from another's. */
  way: ConnectionWay;
  state: ConnectionState;
  /** `SYN-R30`: the state's plain-language meaning, written by the server. */
  state_text: string;
  /** `SYN-R07`: the member who made the connection, which the card names. */
  created_by_member_id: string;
  created_at: string;
  last_successful_sync_at: string | null;
  last_attempt_at: string | null;
  last_attempt_outcome: AttemptOutcome | null;
};

export type ClaimFacts = { claim_address: string; connection: ConnectionFacts };
export type MadeClaimFacts = { claim: ClaimFacts };
export type MadeConnectionFacts = { connection: ConnectionFacts };
export type ConnectionsFacts = { connections: ConnectionFacts[] };

export type ReportedAccountCounts = {
  reported: number;
  mapped: number;
  ignored: number;
  not_tracked: number;
  duplicates: number;
};

export type ReportedAccountFacts = {
  id: string;
  source_account_id: string;
  conn_id: string;
  name: string;
  currency: string;
  state: MappingState;
  spendle_account_id: string | null;
  reported_at: string;
  /** `SYN-R45`: the source's last word on it is older than its last successful answer. */
  no_longer_reported: boolean;
  /** `SYN-R19`: the other connection that already maps this source account, if there is one. */
  duplicate_of_connection_id: string | null;
};

export type ReportedAccountsFacts = {
  connection_id: string;
  reported_by: string;
  last_reported_at: string | null;
  counts: ReportedAccountCounts;
  accounts: ReportedAccountFacts[];
};

export type MadeReportedAccountFacts = { reported_account: ReportedAccountFacts };

export type RunFacts = {
  id: string;
  connection_id: string;
  started_at: string;
  ended_at: string;
  outcome: "SUCCEEDED" | "FAILED";
  added: number;
  updated: number;
  duplicates: number;
  rejected: number;
  snapshots: number;
  error_text: string | null;
};

export type RunsFacts = {
  connection_id: string;
  /** `SYN-R22`: the server's own answer to when the next manual sync is allowed. */
  next_manual_sync_allowed_at: string | null;
  runs: RunFacts[];
};

export type ClaimSubmission = {
  setup_token: string;
  /** `SYN-R33`: a new token for a connection that already exists, which is a re-attach. */
  connection_id?: string;
  name?: string;
};

/** `PPL-R02`: the two values of a PayPal connection by sync, and what to name it. */
export type PayPalCredentialSubmission = {
  client_id: string;
  secret: string;
  name?: string;
};

/** `PPL-R04`: the name alone a PayPal connection by file is made from, which may be left out. */
export type PayPalNameSubmission = {
  name?: string;
};

export type MappingSubmission = {
  name: string;
  type: string;
  visibility: string;
  owner_member_id?: string;
};

function write(method: string, body?: unknown, token?: string | null): RequestInit {
  const headers = new Headers(csrfHeaders(token === undefined ? undefined : token));
  if (body !== undefined) {
    headers.set("content-type", "application/json");
  }
  return {
    method,
    headers,
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
  };
}

function id(connectionId: string): string {
  return encodeURIComponent(connectionId);
}

/* The connections themselves (`SYN-R01`, `SYN-R06` to `SYN-R13`). Only an active Owner gets past
   any of these; a Member or a Viewer is refused by role, and the screen shows the API's sentence. */
export const readConnections = (): Promise<ConnectionsFacts> => apiRequest("connections");

export const claimConnection = (
  submission: ClaimSubmission,
  token?: string | null,
): Promise<MadeClaimFacts> => apiRequest("connections/claim", write("POST", submission, token));

/* `PPL-R01`: PayPal's two ways, each its own act at its own address. Each is a creation, so each answers
   with the connection it made: the page a member lands on is that connection's Edit page, where its
   account is chosen (`SYN-R15`). */
export const addPayPalConnection = (
  submission: PayPalCredentialSubmission,
  token?: string | null,
): Promise<MadeConnectionFacts> =>
  apiRequest("connections/paypal/sync", write("POST", submission, token));

export const addPayPalFileConnection = (
  submission: PayPalNameSubmission,
  token?: string | null,
): Promise<MadeConnectionFacts> =>
  apiRequest("connections/paypal/file", write("POST", submission, token));

export const validateConnection = (
  connectionId: string,
  token?: string | null,
): Promise<MadeConnectionFacts> =>
  apiRequest(`connections/${id(connectionId)}/validate`, write("POST", undefined, token));

export const abandonConnection = (connectionId: string, token?: string | null): Promise<void> =>
  apiRequest(`connections/${id(connectionId)}/abandon`, write("POST", undefined, token));

/** `SYN-R01`: the edit, which is a connection's name and nothing else. */
export const renameConnection = (
  connectionId: string,
  name: string,
  token?: string | null,
): Promise<MadeConnectionFacts> =>
  apiRequest(`connections/${id(connectionId)}`, write("PATCH", { name }, token));

export const disconnectConnection = (
  connectionId: string,
  token?: string | null,
): Promise<MadeConnectionFacts> =>
  apiRequest(`connections/${id(connectionId)}`, write("DELETE", undefined, token));

/* The two reads a connection's own screens are drawn from: its runs (`SYN-R48`) and what its bank
   reported (`SYN-R14`). */
export const readRuns = (connectionId: string): Promise<RunsFacts> =>
  apiRequest(`connections/${id(connectionId)}/runs`);

export const readReportedAccounts = (connectionId: string): Promise<ReportedAccountsFacts> =>
  apiRequest(`connections/${id(connectionId)}/reported-accounts`);

/* The sync itself (`SYN-R22`) and the three decisions about a reported account (`SYN-R15`, `R16`,
   `R20`). A sync answers with the run it made rather than with the connection: what an Owner wants
   to read after starting one is what it did. */
export const syncConnection = (
  connectionId: string,
  token?: string | null,
): Promise<{ run: RunFacts }> =>
  apiRequest(`connections/${id(connectionId)}/sync`, write("POST", undefined, token));

export const mapReportedAccount = (
  connectionId: string,
  reportedAccountId: string,
  submission: MappingSubmission,
  token?: string | null,
): Promise<MadeReportedAccountFacts> =>
  apiRequest(
    `connections/${id(connectionId)}/reported-accounts/${id(reportedAccountId)}/map`,
    write("POST", submission, token),
  );

export const ignoreReportedAccount = (
  connectionId: string,
  reportedAccountId: string,
  token?: string | null,
): Promise<MadeReportedAccountFacts> =>
  apiRequest(
    `connections/${id(connectionId)}/reported-accounts/${id(reportedAccountId)}/ignore`,
    write("POST", undefined, token),
  );

export const unmapReportedAccount = (
  connectionId: string,
  reportedAccountId: string,
  token?: string | null,
): Promise<MadeReportedAccountFacts> =>
  apiRequest(
    `connections/${id(connectionId)}/reported-accounts/${id(reportedAccountId)}/unmap`,
    write("POST", undefined, token),
  );

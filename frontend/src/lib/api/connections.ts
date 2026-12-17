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
  | "NOT_AUTHORIZED"
  // `PLD-R18`: the two outcomes Plaid's own reading of an answer adds. The household's keys are
  // refused (every Plaid connection stops), and a bank has more history than Plaid will send.
  | "PLAID_KEYS_REFUSED"
  | "PLAID_HISTORY_TOO_LARGE";

/** `SYN-R15`, `SYN-R16`: what an Owner has decided about a reported account. */
export type MappingState = "UNMAPPED" | "MAPPED" | "IGNORED";

/** `SYN-R53`: the services a connection may be made with, as the server names them. */
export type ServiceCode = "SIMPLEFIN" | "PAYPAL" | "VENMO" | "PLAID";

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

/**
 * `PLD-R20`: what became of a Plaid Item when a connection was disconnected or removed. `REMOVED`, or
 * `NOT_REMOVED` when `/item/remove` failed and the Item can still show in Plaid's Dashboard. Nothing for
 * every other service.
 */
export type ItemRemoval = "REMOVED" | "NOT_REMOVED";
export type DisconnectedFacts = MadeConnectionFacts & { item_removal: ItemRemoval | null };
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
  /** `PLD-R12`: what Plaid tells of an account beyond its name, which `SYN-R19`'s twin rule reads. */
  institution: string | null;
  mask: string | null;
  kind: string | null;
  subtype: string | null;
  /** `PLD-R12`: why the account cannot be added (an investment account), in the server's sentence. */
  not_mappable_because: string | null;
  /** `SYN-R19`: another live connection that feeds an account this one looks like. */
  twin: TwinFacts | null;
  /** `SYN-R62`: the newest posted date the account held when a mapping was made onto it. */
  switch_over_date: string | null;
  switched_from_connection_id: string | null;
};

/** `SYN-R19`, `SYN-S63`: the connection that already feeds an account a reported account looks like. */
export type TwinFacts = {
  connection_id: string;
  connection_name: string;
  owner_member_id: string;
  owner_name: string;
  /** The twin's own reported account, which *Move the feed to it* names (`SYN-R61`). */
  reported_account_id: string;
};

/** `SYN-R60`: an account the mapping form offers beside *a new account*. */
export type ExistingAccountFacts = {
  id: string;
  name: string;
  type: string;
  newest_posted_date: string | null;
};

export type ReportedAccountsFacts = {
  connection_id: string;
  reported_by: string;
  last_reported_at: string | null;
  counts: ReportedAccountCounts;
  accounts: ReportedAccountFacts[];
  /** `SYN-R60`: the household's accounts that no live connection feeds and a mapping may take. */
  existing_accounts: ExistingAccountFacts[];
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
  /** `PLD-R16`: rows Plaid changed or withdrew after Spendle stored them, which Spendle kept. */
  changed_at_bank: number;
  withdrawn_at_bank: number;
  /** `SYN-R62`: rows left out because the account held them before its feed moved here. */
  before_the_switch: number;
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

/**
 * `PPL-R07`: a new client ID and secret for a connection by sync, which is Edit's own act.
 *
 * The two values are what `PPL-R02` checks, and the connection they are for is the address rather
 * than a field: this act changes one connection's credential and nothing else (`SYN-R33`).
 */
export type PayPalNewCredentialSubmission = {
  client_id: string;
  secret: string;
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

/** `VNM-R01`: the name alone a Venmo connection is made from, which may be left out. */
export type VenmoNameSubmission = {
  name?: string;
};

export type MappingSubmission = {
  /** A new account's name and type, or neither when `existing_account_id` names one (`SYN-R60`). */
  name?: string;
  type?: string;
  /** Left out for an existing account, which keeps the visibility and the owner it has (`SYN-R60`). */
  visibility?: string;
  owner_member_id?: string;
  existing_account_id?: string;
};

/**
 * `ACC-R41` with the approved page: one line of a preview, and what Spendle will do with it.
 *
 * `what` is the code a screen branches on — *Add*, or *Add, left out of reports* for a funding row
 * (`PPL-R15`) — and `will_say` is the sentence the server writes for the three codes that have one: a
 * row PayPal has not completed (`PPL-R22`), a row Spendle already holds (`PPL-R17`), and a row that
 * could not be read. A row that would be stored carries the facts of the row it becomes.
 */
export type ImportPreviewRowFacts = {
  line: number;
  what: string;
  posted_date: string | null;
  description: string;
  payee: string | null;
  amount_minor: number | null;
  will_say: string | null;
  is_a_fee_row: boolean;
};

/**
 * `PPL-R20`, `ACC-R41`: what a PayPal activity file would do, before anything is stored.
 *
 * The five counts are the approved page's own, in its own order, and `will_be_stored` is the number
 * the import will store — the figure `ACC-R45`'s all-or-nothing promise is made visible by before it
 * is applied. `columns_found` is the file's own header read back, which is the page's *Spendle found
 * all the columns that it needs* line (`PPL-R21`).
 */
export type ImportPreviewFacts = {
  file_name: string;
  connection_id: string;
  account_id: string;
  columns_found: string[];
  rows_in_the_file: number;
  shown: number;
  rows: ImportPreviewRowFacts[];
  to_add: number;
  fee_rows: number;
  duplicates: number;
  not_completed: number;
  rejected: number;
  will_be_stored: number;
  /**
   * `VNM-R10`: the month the statement covers and the two balances it states around its rows — the
   * opening one as the file writes it, and the closing one as the balance the import keeps. All five
   * are nothing for a PayPal file, which states no balances at all.
   */
  statement_first_day: string | null;
  statement_last_day: string | null;
  beginning_balance_minor: number | null;
  snapshot_balance_minor: number | null;
  snapshot_balance_date: string | null;
};

export type MadeImportPreviewFacts = { preview: ImportPreviewFacts };

/** `PPL-R22`, `ACC-R47`: a row that was not stored, with its line, its reason and its own text. */
export type RejectedActivityRowFacts = {
  line: number;
  as_the_file_reads: string;
  reason: string;
};

/** `PPL-R17`, `ACC-R47`: a line the account already holds, and the row it already is. */
export type DuplicateActivityRowFacts = {
  line: number;
  as_the_file_reads: string;
  already_stored_id: string | null;
};

/**
 * `PPL-R20`, `ACC-R47`: what an import did, line by line, and the run it recorded.
 *
 * The report is the answer to the import rather than a route a client reads afterwards, and `run` is
 * the same record a sync answers with — so the row a run makes and the row the history shows are one
 * record rather than two (`SYN-R47`).
 */
export type ImportReportFacts = {
  file_name: string;
  connection_id: string;
  account_id: string;
  imported_at: string;
  imported_by_member_id: string;
  rows_in_the_file: number;
  imported: number;
  fee_rows: number;
  duplicates: number;
  not_completed: number;
  rejected: number;
  rejected_rows: RejectedActivityRowFacts[];
  duplicate_rows: DuplicateActivityRowFacts[];
  /** `VNM-R10`: the balance the import kept, or nothing when the file stated none — and nothing at all for a PayPal file. */
  snapshot_balance_minor: number | null;
  snapshot_balance_date: string | null;
  run: RunFacts;
};

export type MadeImportFacts = { report: ImportReportFacts };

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

/**
 * A file, as a browser sends one: multipart, with the session's token in the header of `IDN-R41`.
 *
 * No `content-type` is set, because the browser writes it with the multipart boundary and a header of
 * our own would be a boundary the API cannot read — `accounts.ts`'s own helper for a bank's file.
 */
function upload(form: FormData, token?: string | null): RequestInit {
  return { method: "POST", headers: new Headers(csrfHeaders(token)), body: form };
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

/* `VNM-R01`: Venmo's one way in. One address and one field, because there is nothing else to send — a
   Venmo connection holds no credential and makes no request to Venmo at all (`SPD-R29`), so the venmo
   path has no second act beside it as PayPal's two ways do. */
export const addVenmoConnection = (
  submission: VenmoNameSubmission,
  token?: string | null,
): Promise<MadeConnectionFacts> => apiRequest("connections/venmo", write("POST", submission, token));

export const validateConnection = (
  connectionId: string,
  token?: string | null,
): Promise<MadeConnectionFacts> =>
  apiRequest(`connections/${id(connectionId)}/validate`, write("POST", undefined, token));

/** A staged Plaid connection's removal answers with what became of its Item (`PLD-R20`); others with nothing. */
export const abandonConnection = (
  connectionId: string,
  token?: string | null,
): Promise<{ item_removal: ItemRemoval } | undefined> =>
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
): Promise<DisconnectedFacts> =>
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

/**
 * `SYN-R61`: the feed of a mapped account moves to a reported account of another live connection, in
 * one act after a confirmation that names both. The address is the **old** mapping's.
 */
export const moveFeed = (
  connectionId: string,
  reportedAccountId: string,
  to: { to_connection_id: string; to_reported_account_id: string },
  token?: string | null,
): Promise<MadeReportedAccountFacts> =>
  apiRequest(
    `connections/${id(connectionId)}/reported-accounts/${id(reportedAccountId)}/move`,
    write("POST", to, token),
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

/* `PPL-R07`: the new client ID and secret of a connection by sync, which is Edit's own act. It is a
   creation's own check (`PPL-R02`) over an existing connection, so it answers with the connection it
   left: what an Owner wants to read after pasting is the state the pair left it in. */
export const replacePayPalCredential = (
  connectionId: string,
  submission: PayPalNewCredentialSubmission,
  token?: string | null,
): Promise<MadeConnectionFacts> =>
  apiRequest(`connections/${id(connectionId)}/paypal-credential`, write("POST", submission, token));

/* `PPL-R20` to `PPL-R23`: a PayPal activity file, read once to be checked and once to be stored.
   Both acts are addressed by the **connection** rather than by an account, because `PPL-R20` puts a
   file's rows on the account that connection's own household-currency balance is mapped to, and
   neither carries anything but the file: `PPL-R21` reads it by its own header, so there is no mapping
   to send and no column to name. */
export const previewPayPalFile = (
  connectionId: string,
  form: FormData,
  token?: string | null,
): Promise<MadeImportPreviewFacts> =>
  apiRequest(`connections/${id(connectionId)}/import/preview`, upload(form, token));

export const importPayPalFile = (
  connectionId: string,
  form: FormData,
  token?: string | null,
): Promise<MadeImportFacts> => apiRequest(`connections/${id(connectionId)}/import`, upload(form, token));


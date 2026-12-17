/**
 * The connection screens' words: how a state, the outcome of an attempt and an instant are said.
 *
 * `SYN-R30`'s sentence is deliberately **not** here. It arrives in the response as `state_text`,
 * written by `sync/domain/states.py`'s `MEANING`, so no screen invents a second one; what this
 * module holds are the five states' own short names (`SYN-R29`), how a connection reads (`SYN-R58`)
 * and the phrases that go beside them.
 * Every one of them is text rather than a colour, which is `SYN-R31` and `SPD-R34` both.
 *
 * `moment` is this area's own rather than either neighbour's, which is phase 2's decision 10 applied
 * again: the approved phase 3 mocks draw an instant day-first with a 24-hour time ("29 Nov 2026,
 * 06:14"), and an area that borrowed another's format would move when that one did.
 */
import type {
  AttemptOutcome,
  ConnectionState,
  ConnectionWay,
  ServiceCode,
} from "../../lib/api/connections";

/** `SYN-R29`: the five states, named as `failure-states.html` names them. */
export const STATE_WORDS: Record<ConnectionState, string> = {
  ACTIVE: "Active",
  NEEDS_ATTENTION: "Needs attention",
  PAYMENT_DUE: "Payment due",
  NEEDS_REATTACH: "Needs re-attach",
  DISCONNECTED: "Disconnected",
};

/**
 * `SYN-R54`, `SYN-R58`: how a connection reads, as the small word a row and a page head say after the
 * service.
 *
 * The two words are here rather than on the service's entry in `services.ts`, because the way is a fact
 * of the connection and not of the service (`SYN-R58`): a later service may offer both, and the words
 * are the same two whichever one does. They are drawn as text, so a reader is told why one row offers
 * Sync now and another Import file (`SPD-R34`).
 */
export const WAY_WORDS: Record<ConnectionWay, string> = {
  SYNC: "by sync",
  FILE: "by file",
};

/** What the last attempt came to (`SYN-R07`), which is the outcome and not the state it left. */
export const OUTCOME_WORDS: Record<AttemptOutcome, string> = {
  SUCCEEDED: "worked",
  PAYMENT_REQUIRED: "refused — the bridge subscription has lapsed",
  CREDENTIAL_REFUSED: "refused — the bank no longer accepts the sign-in",
  REFUSED: "refused",
  UNAVAILABLE: "the bank didn't answer",
  UNREADABLE: "the bank's reply wasn't readable",
  REPORTED_AN_ERROR: "the answer named this connection as one it could not serve",
  // `PPL-R18`: only a PayPal connection ever holds this one, so its word names PayPal rather than
  // the bank the other words do.
  NOT_AUTHORIZED: "refused — PayPal does not allow Transaction search",
  // `PLD-R18`: the two outcomes only a Plaid connection ever holds, in words that name Plaid.
  PLAID_KEYS_REFUSED: "refused — Plaid does not accept the household keys",
  PLAID_HISTORY_TOO_LARGE: "Plaid cannot send this bank's history",
};

/** `SYN-R47`: the two words a finished run's outcome may be, and no third. */
export const RUN_WORDS: Record<string, string> = {
  SUCCEEDED: "Succeeded",
  FAILED: "Failed",
};

/**
 * `PPL-R15`, `ACC-R41`: the two words a preview's last column says for a row Spendle would store.
 *
 * The code is what a client branches on and the sentence is what a member reads, so the two codes
 * that are one word each are here and the three that carry a sentence (`PPL-R22`, `PPL-R17`) are the
 * server's own, printed from `will_say` rather than written here.
 */
export const WHAT_WORDS: Record<string, string> = {
  ADD: "Add",
  ADD_LEFT_OUT_OF_REPORTS: "Add, left out of reports",
};

/** What the preview's last column says about one line, in the answer's own words. */
export function willWords(row: { what: string; will_say: string | null }): string {
  return WHAT_WORDS[row.what] ?? row.will_say ?? row.what;
}

/** One count and its noun, in the singular for one: *1 transaction*, *2 transactions*. */
function transactions(count: number): string {
  return `${String(count)} ${count === 1 ? "transaction" : "transactions"}`;
}

/**
 * `PLD-R16`, `SYN-R62`: what a run says about the rows it did not store as it would have, in the words of
 * `docs/mocks/phase-27-plaid/view-plaid.html`, or nothing when it has no such rows.
 *
 * A row Plaid changed or withdrew after Spendle stored it is kept as it was, and a row dated on or before
 * the switch-over is not stored at all. The counts are the server's and the sentences are the page's,
 * because a count is a fact and the words around it are how a member reads it.
 */
export function whatARunLeftAlone(run: {
  changed_at_bank?: number;
  withdrawn_at_bank?: number;
  before_the_switch?: number;
}): string | null {
  const changed = run.changed_at_bank ?? 0;
  const withdrawn = run.withdrawn_at_bank ?? 0;
  const before = run.before_the_switch ?? 0;
  const sentences = [
    changed === 0
      ? null
      : `Plaid changed ${transactions(changed)} after Spendle stored ${
          changed === 1 ? "it" : "them"
        }. Spendle kept the ${changed === 1 ? "transaction" : "transactions"} as ${
          changed === 1 ? "it was" : "they were"
        }.`,
    withdrawn === 0
      ? null
      : `Plaid withdrew ${transactions(withdrawn)} after Spendle stored ${
          withdrawn === 1 ? "it" : "them"
        }. Spendle kept ${withdrawn === 1 ? "it" : "them"}.`,
    before === 0
      ? null
      : `Spendle did not store ${transactions(before)}, because the account held ${
          before === 1 ? "it" : "them"
        } before its feed moved to this connection.`,
  ].filter((one): one is string => one !== null);
  return sentences.length === 0 ? null : sentences.join(" ");
}

/** The word a fact is said in, or the fact itself when this screen has no word for it (`SPD-R34`). */
function word(words: Record<string, string>, value: string): string {
  return words[value] ?? value;
}

/**
 * `PLD-R19`: the state's word, which is the task's own for a Plaid connection that must sign in again.
 *
 * The pill says *Sign in again* and not *Needs re-attach* because it names what the member does
 * (`docs/mocks/phase-27-plaid/README.md`, decision 3). The other four states keep their words.
 */
export const stateWords = (state: ConnectionState, service?: ServiceCode): string =>
  service === "PLAID" && state === "NEEDS_REATTACH" ? "Sign in again" : word(STATE_WORDS, state);
export const wayWords = (way: ConnectionWay): string => word(WAY_WORDS, way);
export const outcomeWords = (outcome: string | null): string =>
  outcome === null ? "no attempt yet" : word(OUTCOME_WORDS, outcome);
export const runWords = (outcome: string): string => word(RUN_WORDS, outcome);

/** `SPD-R05`, `SPD-R06`: an instant in the household's zone, as the mocks draw one. */
export function moment(instant: string, timeZone: string): string {
  const when = new Date(instant);
  if (Number.isNaN(when.getTime())) {
    return instant;
  }
  return new Intl.DateTimeFormat("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
    timeZone,
  }).format(when);
}

/** An instant that may not be there yet: "never" rather than a blank or a wrong time. */
export function momentOrNever(instant: string | null, timeZone: string): string {
  return instant === null ? "never" : moment(instant, timeZone);
}

/**
 * `SYN-R54`: a day in the household's zone, without a time — the day of a connection's last import.
 *
 * A connection that reads files has no sync, so what its *Last synced* cell names is the day of the
 * file it last took, as the approved drawing writes it (`27 Nov 2026 (file)`). It is the same zone and
 * the same day-first shape as `moment`, so the two can never disagree about which day a moment is on.
 */
export function day(instant: string, timeZone: string): string {
  const when = new Date(instant);
  if (Number.isNaN(when.getTime())) {
    return instant;
  }
  return new Intl.DateTimeFormat("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone,
  }).format(when);
}

/** A day that may not be there yet: "never" rather than a blank or a wrong date. */
export function dayOrNever(instant: string | null, timeZone: string): string {
  return instant === null ? "never" : day(instant, timeZone);
}

/**
 * `SYN-R21`: the household's sync hour, as an Owner reads it — "06:00", never a time in a zone the
 * reader is not in. It is the household's own clock (`SPD-R06`), which is what the schedule panel
 * says beside the figure.
 */
export function syncHourWords(hour: number): string {
  return `${String(hour).padStart(2, "0")}:00`;
}

/**
 * `SYN-R16` as restated, `SYN-R54`: the word a mapped account's press carries.
 *
 * A connection by sync is stopped, and a connection by file's imports are — the approved drawings'
 * own two words (`docs/mocks/phase-21-connections/edit.html`,
 * `docs/mocks/phase-24-venmo/edit-venmo.html`), and the way is what decides which one a connection's
 * account shows (`SYN-R58`).
 */
export const UNMAP_WORDS: Record<ConnectionWay, string> = {
  SYNC: "Stop syncing",
  FILE: "Stop the imports",
};

/**
 * `VNM-R02`, `PPL-R04`, `SYN-R15` as restated: the reason under the mapping form's *Type* for a
 * connection whose one reported account is the balance at its payment service.
 *
 * The words are the approved drawing's (`docs/mocks/phase-25-wallet-mapping/map-wallet.html`, decision
 * 2), with the service's own word in place of Venmo's (`VNM-R14`, `PPL-R19`): the field says **Wallet**
 * because that is the type the act creates, and the sentence says what a wallet is for, so a member
 * learns why there is no choice rather than finding a select gone. It is the drawing's sentence and not
 * the API's refusal (`SYN-R15`): the two share their first clause and the drawing says the member's
 * side of it.
 */
export function theServicesTypeReason(subject: string): string {
  return `This is the balance you keep at ${subject}, and a balance at a payment service is always a wallet in Spendle. It is what a transfer to your bank is linked against, so there is nothing to choose here.`;
}

/**
 * `VNM-R14`: the sentence an `ACTIVE` Venmo connection is shown when its account is not chosen yet.
 *
 * `SYN-R30`'s own sentence arrives with the connection, written by the server, and the server is
 * handed a service, a state and an outcome — nothing else (`sync/domain/states.py`). Whether the
 * connection has an account is a fact only the page's reads can answer, which is why this one
 * sentence is the page's: `VNM-R14` gives the service two `ACTIVE` sentences and names this one for
 * the connection with no account, and the page draws it in place of the other rather than beside it —
 * a connection has one state and one sentence. It is Venmo's alone: the same gap is still open for
 * PayPal (`PPL-R19`), whose connection by file keeps `SYN-R30`'s words.
 */
export const THE_ACCOUNT_IS_NOT_CHOSEN =
  "Select the account of this connection on Edit. Then import a statement from Venmo.";

/**
 * `ACC-R44`: a file's size as a member reads it, in the unit the drawing names it by.
 *
 * The browser states the bytes (`File.size`), and a member reads *14 KB* rather than 14336. A file this
 * project accepts is at most 5 MB (`ACC-R44`), so the megabytes case is the refusal's edge rather than
 * a length a member works in, and one decimal is as much as it says.
 */
export function sizeWords(bytes: number): string {
  if (bytes < 1024) {
    return `${String(bytes)} B`;
  }
  if (bytes < 1024 * 1024) {
    return `${String(Math.round(bytes / 1024))} KB`;
  }
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

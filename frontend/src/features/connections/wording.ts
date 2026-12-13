/**
 * The connection screens' words: how a state, the outcome of an attempt and an instant are said.
 *
 * `SYN-R30`'s sentence is deliberately **not** here. It arrives in the response as `state_text`,
 * written by `sync/domain/states.py`'s `MEANING`, so no screen invents a second one; what this
 * module holds are the five states' own short names (`SYN-R29`) and the phrases that go beside them.
 * Every one of them is text rather than a colour, which is `SYN-R31` and `SPD-R34` both.
 *
 * `moment` is this area's own rather than either neighbour's, which is phase 2's decision 10 applied
 * again: the approved phase 3 mocks draw an instant day-first with a 24-hour time ("29 Nov 2026,
 * 06:14"), and an area that borrowed another's format would move when that one did.
 */
import type { AttemptOutcome, ConnectionState } from "../../lib/api/connections";

/** `SYN-R29`: the five states, named as `failure-states.html` names them. */
export const STATE_WORDS: Record<ConnectionState, string> = {
  ACTIVE: "Active",
  NEEDS_ATTENTION: "Needs attention",
  PAYMENT_DUE: "Payment due",
  NEEDS_REATTACH: "Needs re-attach",
  DISCONNECTED: "Disconnected",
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
};

/** `SYN-R47`: the two words a finished run's outcome may be, and no third. */
export const RUN_WORDS: Record<string, string> = {
  SUCCEEDED: "Succeeded",
  FAILED: "Failed",
};

/** The word a fact is said in, or the fact itself when this screen has no word for it (`SPD-R34`). */
function word(words: Record<string, string>, value: string): string {
  return words[value] ?? value;
}

export const stateWords = (state: ConnectionState): string => word(STATE_WORDS, state);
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
 * `SYN-R21`: the household's sync hour, as an Owner reads it — "06:00", never a time in a zone the
 * reader is not in. It is the household's own clock (`SPD-R06`), which is what the schedule panel
 * says beside the figure.
 */
export function syncHourWords(hour: number): string {
  return `${String(hour).padStart(2, "0")}:00`;
}

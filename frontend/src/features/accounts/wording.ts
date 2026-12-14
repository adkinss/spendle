/**
 * The money area's words: how a fact is said, and how an amount and a date are written.
 *
 * Three of these are the parent spec's rules rather than choices. Money is rendered with its symbol,
 * its thousands separators, two decimals and a sign (`SPD-R08`). A posted date is a calendar date,
 * so it is formatted in UTC and never shifted by whoever is reading it (`SPD-R04`). And a state is
 * always said in words as well as drawn, because a state is never carried by colour alone
 * (`SPD-R34`) — which is why every unknown value falls back to itself rather than to a blank.
 *
 * `moment` is this area's own rather than the identity screens': the approved phase 2 mocks draw an
 * instant day-first with a 24-hour time ("21 Nov 2026, 06:14"), which is what a member reads here.
 *
 * A row's category is not here, because a category is a read rather than a word: its name and its id
 * come from the household's own list (`./categories`, `CAT-R01`), which is the one place the set
 * lives.
 */

export const TYPE_WORDS: Record<string, string> = {
  CHECKING: "Checking",
  SAVINGS: "Savings",
  CREDIT_CARD: "Credit card",
  CASH: "Cash",
  LOAN: "Loan",
  // `ACC-R02`: the seventh type, drawn sixth so that *Other* stays last — the order the account form
  // offers them in (decision 7 of `docs/mocks/phase-22-paid-through/README.md`).
  WALLET: "Wallet",
  OTHER: "Other",
};

export const VISIBILITY_WORDS: Record<string, string> = {
  SHARED: "Shared",
  PRIVATE: "Private",
};

export const STATUS_WORDS: Record<string, string> = {
  ACTIVE: "Active",
  ARCHIVED: "Archived",
};

export const ORIGIN_WORDS: Record<string, string> = {
  MANUAL: "Hand",
  IMPORT: "Imported",
  SYNC: "Synced",
};

/** The word a fact is said in, or the fact itself when this screen has no word for it. */
function word(words: Record<string, string>, value: string): string {
  return words[value] ?? value;
}

export const typeWords = (type: string): string => word(TYPE_WORDS, type);
export const visibilityWords = (visibility: string): string => word(VISIBILITY_WORDS, visibility);
export const statusWords = (status: string): string => word(STATUS_WORDS, status);
export const originWords = (origin: string): string => word(ORIGIN_WORDS, origin);

/**
 * `SPD-R08`: an amount with its currency, its separators, two decimals and its own sign.
 *
 * The sign is explicit for money that moved and absent for nothing at all: `SPD-R08` asks for one for
 * negative values and deltas, and `$0.00` is neither. `signed: false` is for a **balance**, which is a
 * figure rather than a movement — the statement's closing balance, and the balance the accounts area
 * shows — so a member reads `$86.15` where an amount of the same size would read `+$86.15`. The digits
 * are the amount's own, in minor units, divided by a hundred at this one place (`SPD-R01`). A currency
 * whose minor unit is not a hundredth — the yen, say — is not handled: the household holds one currency
 * (`SPD-R07`) and phase 2 is written for the dollar.
 */
export function money(minorUnits: number, currency: string, signed = true): string {
  const shown = new Intl.NumberFormat("en-US", {
    style: "currency",
    currency,
    currencyDisplay: "narrowSymbol",
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(Math.abs(minorUnits) / 100);
  if (minorUnits === 0 || !signed) {
    return shown;
  }
  return `${minorUnits < 0 ? "-" : "+"}${shown}`;
}

/** The minor units of an amount, plainly, for a column that is about the stored integer. */
export function units(minorUnits: number): string {
  return String(minorUnits);
}

/**
 * `SPD-R05`, `SPD-R06`: an instant in the member's own zone, as the mocks draw one. */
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

/** `SPD-R04`: a posted date as the day it is, in UTC, so no reader's zone can move it. */
export function postedWords(postedDate: string): string {
  const parts = /^(\d{4})-(\d{2})-(\d{2})$/.exec(postedDate);
  if (parts === null) {
    return postedDate;
  }
  const at = Date.UTC(Number(parts[1]), Number(parts[2]) - 1, Number(parts[3]));
  return new Intl.DateTimeFormat("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(at));
}

/** A month as a member names it: `2026-11` is November 2026 (`SPD-R06`). */
export function monthWords(month: string): string {
  const parts = /^(\d{4})-(\d{2})$/.exec(month);
  if (parts === null) {
    return month;
  }
  const index = Number(parts[2]);
  if (index < 1 || index > 12) {
    return month;
  }
  return new Intl.DateTimeFormat("en-GB", {
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(Date.UTC(Number(parts[1]), index - 1, 1)));
}

/**
 * Whose account it is: "You" when it is the reader's, and otherwise the member's id.
 *
 * A name would be friendlier, and `GET /api/members` is an Owner's screen (`IDN-R11`), so a Member
 * reading the accounts of a household they belong to cannot be told another member's name at all —
 * which is the same limit an account's owner id has everywhere else. The id is shortened to the first
 * eight characters, the way phase 1 shortens a session id (`IDN-R38`), because a list of full uuids
 * is unreadable and the handle is enough to tell two rows apart.
 */
export function ownerWords(ownerMemberId: string, viewerMemberId: string | null): string {
  if (viewerMemberId !== null && ownerMemberId === viewerMemberId) {
    return "You";
  }
  return ownerMemberId.slice(0, 8);
}

/**
 * The words the Plaid accounts and Move feed say, from what Plaid reports about an account (`PLD-R12`).
 *
 * `docs/mocks/phase-27-plaid/edit-plaid.html`, `edit-plaid-map.html`, `move-feed.html` and
 * `move-feed-confirm.html` are the approved drawings, and each sentence here is written as they write
 * it. What the server sends is a set of facts (`kind`, `subtype`, `mask`); the words around them are the
 * page's, because a fact is not a sentence a member can read.
 */
import { postedWords } from "../accounts/wording";
import type { ReportedAccountFacts, ServiceCode } from "../../lib/api/connections";
import { serviceWords } from "./services";

/** What Plaid calls the kinds it reports, in the words a member uses for the account (`PLD-R12`). */
const KIND_WORDS: Record<string, string> = {
  checking: "Checking",
  savings: "Savings",
  "money market": "Savings",
  "credit card": "Credit card",
  cd: "Savings",
  "cash management": "Checking",
  paypal: "Wallet",
  prepaid: "Cash",
  loan: "Loan",
  mortgage: "Loan",
  student: "Loan",
  auto: "Loan",
};

/** The kind of a reported account as a member says it: *Checking*, *Credit card*, or the raw word. */
export function kindWords(account: ReportedAccountFacts): string | null {
  // A fact the source did not state is nothing, whether the answer says `null` or leaves it out.
  const subtype = account.subtype?.toLowerCase() ?? null;
  if (subtype !== null && KIND_WORDS[subtype] !== undefined) {
    return KIND_WORDS[subtype];
  }
  const kind = account.kind?.toLowerCase() ?? null;
  if (kind === "credit") {
    return "Credit card";
  }
  if (kind === "loan") {
    return "Loan";
  }
  if (kind === null) {
    return null;
  }
  return kind.charAt(0).toUpperCase() + kind.slice(1);
}

/** `PLD-R12`: *Checking · ends in 4821*, or what is known of an account that has no digits. */
export function whatAnAccountIs(account: ReportedAccountFacts): string | null {
  const kind = kindWords(account);
  const ends = account.mask === null || account.mask === undefined ? null : `ends in ${account.mask}`;
  const parts = [kind, ends].filter((one): one is string => one !== null);
  return parts.length === 0 ? null : parts.join(" · ");
}

/** The lower-case form of the kind, as a sentence names one: *a credit card account*. */
export function kindInASentence(account: ReportedAccountFacts): string {
  return (kindWords(account) ?? "account").toLowerCase();
}

/** `SYN-R60`, `SYN-R62`: the last day an account that exists holds, or nothing when it holds no row. */
export function lastTransactionWords(newestPostedDate: string | null): string {
  return newestPostedDate === null
    ? "no transaction yet"
    : `last transaction ${postedWords(newestPostedDate)}`;
}

/** `SYN-R62`: what the switch-over date means, said before the Owner chooses the account. */
export function switchOverWords(newestPostedDate: string | null): string[] {
  if (newestPostedDate === null) {
    return ["Spendle stores every transaction that Plaid sends for it."];
  }
  return [
    `Spendle stores no transaction dated on or before ${postedWords(newestPostedDate)}.`,
    "The account holds those already. Spendle stores the transactions after that day. You can add a missing one by hand.",
  ];
}

/** *First Platypus Bank (Plaid, Sam)*: a connection, its service and its Owner, as Move feed names one. */
export function connectionWords(name: string, service: ServiceCode, ownerName: string | null): string {
  return ownerName === null
    ? `${name} (${serviceWords(service)})`
    : `${name} (${serviceWords(service)}, ${ownerName})`;
}

/** `SYN-R61`: the sentence the confirmation opens with, naming the account and both services. */
export function moveFeedSentence(
  accountName: string,
  from: { name: string; service: ServiceCode },
  to: { name: string; service: ServiceCode },
): string {
  return `Spendle reads ${accountName} from ${from.name} (${serviceWords(from.service)}). Spendle will read it from ${to.name} (${serviceWords(to.service)}) instead. The account keeps every transaction, split, link, category and tag.`;
}

/** `SYN-R62`: the price of the move, stated plainly before it is made. */
export const MOVE_FEED_PRICE =
  "The two services give one purchase two ids, so Spendle cannot tell a repeat from a new transaction. If the old connection missed a transaction in that time, you can add it by hand.";

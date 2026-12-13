/**
 * The words and the address-words that the two tables of suggested pairs share.
 *
 * `ACC-R77` says the purchases paid through a wallet are read and answered as `ACC-R57` and `ACC-R58`
 * say of the transfers, so the two tables on `/accounts/review` say the same things the same way: the
 * heading's tick, a row's tick, what a press came to, and how a table's own two address words are read.
 * They are held here rather than in either table, so one page cannot answer the same press in two
 * voices, and a wording pass has one place to land.
 */
import type { BulkAnswerFacts } from "../../lib/api/accounts";

/** `ACC-R58`: the heading's tick, which is the page's own select-all and says so. */
export const TICK_THE_PAGE = "Tick every pair on this page";

/** `ACC-R58`: a row's tick names the pair it is about, because a screen reader reads no table. */
export function tickWords(left: string, right: string): string {
  return `Tick the pair across ${left} and ${right}`;
}

/**
 * What a press came to, in words (`ACC-R58`): what was answered, and what was refused.
 *
 * The member's words of 2026-12-08 (`docs/mocks/phase-13-accounts-destination/README.md`): **Linked 11.
 * 1 could not be linked.** rather than "Linked 11 as transfers · 1 refused", which says the same thing
 * in a machine's voice. `ACC-R77` gives this sentence to both tables; the second table's own drawn
 * state says it as *Spendle linked 1 pair. It did not link 1 pair.*, and that drawing is not followed
 * here: `ACC-R77` answers these pairs as `ACC-R58` says of the transfers, and two sentences for one
 * press on one page would be worse than one.
 */
export function answerWords(answer: BulkAnswerFacts): string {
  const act = answer.action === "LINK" ? "linked" : "dismissed";
  const done = answer.action === "LINK" ? "Linked" : "Dismissed";
  const head =
    answer.answered.length === 0 ? `Nothing was ${act}.` : `${done} ${String(answer.answered.length)}.`;
  return answer.refused.length === 0
    ? head
    : `${head} ${String(answer.refused.length)} could not be ${act}.`;
}

/**
 * The page and the size a table's own two address words ask for, and the key its read is cached under.
 *
 * The key is the address's own words rather than a number a caller picked, because **two readers share
 * it**: the table, and the Accounts item that carries the count over the whole scope (`NAV-R06`). One
 * key means one read, so the item's figure and the page's own count are the same answer and cannot
 * disagree (decision 7 of `docs/mocks/phase-13-accounts-destination/README.md`).
 */
export function thePageAsked(
  params: URLSearchParams,
  words: { page: string; size: string; defaultSize: number },
): { page: number | undefined; perPage: number; onThisPage: string } {
  const asked = params.get(words.page);
  const page = asked === null ? undefined : Number(asked);
  const perPage = Number(params.get(words.size) ?? words.defaultSize);
  return { page, perPage, onThisPage: `${page ?? 1}/${perPage}` };
}

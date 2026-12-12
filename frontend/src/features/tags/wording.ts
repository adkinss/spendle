/**
 * The tags area's words: how a scope and a colour are said.
 *
 * `TAG-R04` draws a tag as its name and its colour together, so a colour alone never names one
 * (`SPD-R34`) — and the words a colour is said in are `CAT-R05`'s palette, which the categories area
 * already names. This module reads them from there rather than keeping a second copy that could
 * drift, which is exactly what the categories area does with the accounts area's `money`: one rule,
 * one list, one place it is written.
 *
 * `scopeWords` is this area's own. `TAG-R04` makes a tag global or tied to exactly one category, and
 * the approved `settings-tags.html` draws the first as *Everywhere* and the second as the category's
 * own name. The API answers a scope as both its id and its name, so the screen says the name it was
 * handed and falls back to *Everywhere* only where there is none.
 */
export { COLOR_TOKENS, colorToken, colorWords } from "../categories/wording";

/** `TAG-R05`: the limit a household holds, which is the domain's own and not a screen's choice. */
export const TAG_LIMIT = 200;

/** `TAG-R04`: the word a scope is said in — the category's name, or *Everywhere* where there is none. */
export function scopeWords(categoryName: string | null): string {
  return categoryName ?? "Everywhere";
}

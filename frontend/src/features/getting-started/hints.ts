/**
 * The one line each of the three screens carries while its step is not done (`GST-R14`).
 *
 * A hint sits above the screen's own controls and changes none of them: it says what the step is for
 * and, where the screen can act on it, offers one press that acts. The transfers' hint describes the
 * presses already there — the whole page ticked, then answered in one press (`ACC-R58`) — and the
 * queue's press is the queue's own narrowing, set in the address, so nothing new is read (`CAT-R39`).
 *
 * They are held here rather than in each screen so the guide's own page, the card and the three hints
 * say the same thing about the same step, and so a wording pass has one place to land.
 */

/** `/accounts/review`: a household with hundreds of pairs has hundreds of presses otherwise. */
export const THE_TRANSFERS_HINT = "Tip: select the whole page, then press Link.";

/** The press that hint describes, which is the page's own select-all made nearer. */
export const SELECT_ALL = "Select all";

/** `/bills/candidates`: what confirming a bill does for the Forecast, in one sentence. */
export const THE_BILLS_HINT = "Tip: confirm your real bills so the Forecast can plan for them.";

/** `/transactions/review`: the household window as one press (`CAT-R39`). */
export const SHOW_THE_WINDOW = "Show last 3 months";

/**
 * The queue's line, which names both sides of the window: what waits inside it, and what waits
 * outside it. A household that starts with the last three months is told what that leaves.
 */
export function theQueueHint(inside: number, outside: number): string {
  const rest =
    outside === 0
      ? "Nothing older is waiting."
      : `${outside.toLocaleString("en-US")} more ${outside === 1 ? "is" : "are"} older.`;
  return `Tip: start with the last 3 months (${inside.toLocaleString("en-US")}). That's what the Forecast uses. ${rest}`;
}

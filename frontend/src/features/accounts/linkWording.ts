/**
 * The words of an unlink, one set for each kind of link (`ACC-R71`).
 *
 * `ACC-R71` asks the act to name itself, and the two kinds are two different acts: a transfer stops
 * being one movement of money, and a purchase paid through a wallet stops being one purchase — the
 * second is the one whose sentence has to say what changes in the figures, because `ACC-R74` had left
 * the funding out of them and `ACC-R75` puts it back. The words are the drawings' own
 * (`docs/mocks/phase-20-confirmations-and-icon-acts/confirmations-money.html` for the transfer and
 * `docs/mocks/phase-22-paid-through/confirm-and-wallet.html` for the purchase), and they stand here
 * rather than in either screen because the list's row and the pair's own page both ask the same
 * question.
 */
export type UnlinkKind = "transfer" | "paid_through";

export const UNLINK_WORDS: Record<UnlinkKind, { title: string; body: string; confirm: string }> = {
  transfer: {
    title: "Unlink the transfer?",
    body: "The two transactions stop being one transfer. Each keeps its own category and its own amount, and you can link them again.",
    confirm: "Unlink the transfer",
  },
  paid_through: {
    title: "Unlink the purchase?",
    body: "The two transactions are no longer one purchase. Spendle counts the row in your bank account as spending again. Until you link the two again, Spendle counts the purchase two times.",
    confirm: "Unlink the purchase",
  },
};

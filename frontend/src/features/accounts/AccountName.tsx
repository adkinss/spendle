/**
 * An account's name, with the drawn wallet in front of a wallet's (`ACC-R02`).
 *
 * Decision 2 of `docs/mocks/phase-22-paid-through/README.md`: a wallet is marked by the glyph phase 21
 * drew for PayPal rather than by a colour, so the purchase side of a pair is found by reading. The
 * glyph is the drawing and the word beside it is what a reader is told, because a fact is never
 * carried by a drawing alone (`SPD-R34`).
 *
 * The name falls back to the id when the account is not in the read the screen holds, as every list
 * of this area does, so a row is never drawn nameless.
 */
import type { JSX } from "react";

import { WalletGlyph } from "../../app/icons";
import type { AccountFacts } from "../../lib/api/accounts";

export function AccountName({
  account,
  id,
}: {
  account: AccountFacts | undefined;
  id: string;
}): JSX.Element {
  return (
    <span className="inline-flex items-center gap-1">
      {account?.type === "WALLET" ? (
        <>
          <WalletGlyph size={14} />
          <span className="sr-only">Wallet</span>
        </>
      ) : null}
      {account?.name ?? id}
    </span>
  );
}

/**
 * `ACC-R59`: the confirmation that stands between a press and an act that ends an account.
 *
 * The two acts that end one — *Archive this account* and *Delete this account* — each open it, and the
 * act goes only on its own press. Because the archive is offered twice, on the account's own page and on
 * its row of the accounts list, this is one component rather than two dialogs: `ACC-R71` says the
 * list's press opens **the same confirmation the account's own page opens**, and one component is how
 * that stays true as the words change.
 *
 * The act's own word is typed before its control is available (`ACC-R59`), and the words are the act's
 * own label, so nothing about what to type has to be remembered. A refusal is drawn inside the dialog —
 * the API's own sentence, where the act was asked — so a member who has typed the words reads why
 * without losing what they typed.
 */
import { type JSX } from "react";

import type { AccountFacts } from "../../lib/api/accounts";
import { ConfirmDialog } from "./ConfirmDialog";

/** Which of the two acts that end an account is being confirmed (`ACC-R59`). */
export type Ending = "ARCHIVE" | "DELETE";

/** The words each act speaks, which are its own button's words (`ACC-R59`). */
export const THE_ENDINGS = {
  ARCHIVE: { title: "Archive this account?", verb: "Archive this account", label: "Archive this account" },
  DELETE: { title: "Delete this account?", verb: "Delete this account", label: "Delete this account" },
} as const;

export function AccountEndingDialog({
  account,
  ending,
  refusal,
  pending,
  onCancel,
  onConfirm,
}: {
  account: AccountFacts;
  ending: Ending;
  refusal: string | null;
  pending: boolean;
  onCancel: () => void;
  onConfirm: () => void;
}): JSX.Element {
  return (
    <ConfirmDialog
      title={THE_ENDINGS[ending].title}
      body={
        ending === "ARCHIVE"
          ? `${account.name} is kept, with its whole history — every one of its transactions still reads back and its balance still counts toward your net worth. What changes is that it takes no new entry and leaves your account list.`
          : `${account.name} and the transactions it holds are removed for good, and the deletion is recorded in the audit trail with the account's full record. This one has no undo.`
      }
      phrase={THE_ENDINGS[ending].verb}
      phraseLabel={`Type ${THE_ENDINGS[ending].verb} to confirm`}
      confirmLabel={THE_ENDINGS[ending].label}
      refusal={refusal}
      pending={pending}
      onCancel={onCancel}
      onConfirm={onConfirm}
    />
  );
}

/**
 * The confirmation that stands between a press and an act that cannot be waved away.
 *
 * `ACC-R59` is the account's two ending acts, and they are drawn by `AccountEndingDialog` rather than
 * here: the dialog names the account, says what the act does to it, and keeps the act's own control
 * unavailable until the act's own label has been typed into the box — the words are the button's own,
 * so nothing about what to type has to be remembered. Every other act of the phase-20 amendment asks
 * with **one press and nothing typed** (`SPD-R38`: a typed word where nothing can put the thing back,
 * one press where something can), and each of those names what it is about: `ACC-R61` a transaction's
 * delete, naming the row field by field; `TAG-R14` and `ACC-R69` the tags of a transaction, naming the
 * tags; `CAT-R43` a rule's delete; `ACC-R71` an account archived from the accounts list — which is
 * `AccountEndingDialog` again, the same dialog the account's own page opens — a member's access to one
 * account, and a transfer link; `BIL-R39` a bill's payment link and a candidate's dismissal, the second
 * naming the candidate's evidence; `INS-R34` a finding's dismissal, naming the engine's own sentence;
 * and `SYN-R52` a connection that never attached, naming it and the day it was claimed.
 *
 * Three things are the caller's. The words — the heading, the sentence, the label of the confirm button
 * and the phrase to type where there is one — because they are the act's rather than the dialog's.
 * `summary`, because an act about rows, tags, candidates, findings or connections is named by drawing
 * them. `refusal`, because a refusal is the API's own sentence and, per the amendment's decision 4, it is
 * drawn inside the dialog rather than under the buttons, so a member who has typed the words is told
 * which rule stopped the act without losing what they typed. And `pending`, so the confirm cannot be
 * pressed twice while the first press is on its way.
 *
 * What it deliberately is not: there is no Escape handler, no click-outside handler and no focus trap
 * in this change. The application's other two dialogs have none either, and adding them to one of the
 * three alone would be a difference a member would feel rather than a fix (decision 6).
 */
import { useState, type JSX, type ReactNode } from "react";

import { Banner, Button, inputClass } from "../../components/ui/primitives";

export function ConfirmDialog({
  title,
  body,
  summary,
  phrase,
  phraseLabel,
  confirmLabel,
  confirmSkin = "primary",
  refusal = null,
  pending = false,
  onCancel,
  onConfirm,
}: {
  title: string;
  body: ReactNode;
  summary?: ReactNode;
  /** `ACC-R59`: the act's own words, which must be typed before the act's button is available. */
  phrase?: string;
  phraseLabel?: string;
  confirmLabel: string;
  confirmSkin?: "primary" | "danger";
  refusal?: string | null;
  pending?: boolean;
  onCancel: () => void;
  onConfirm: () => void;
}): JSX.Element {
  const [typed, setTyped] = useState("");
  // The words are trimmed and otherwise exact (decision 7): a member who pastes the phrase with a
  // stray space around it should not be told they got it wrong, and a member who is not reading the
  // dialog still cannot get through. With no phrase at all there is nothing to type.
  const ready = phrase === undefined || typed.trim() === phrase;

  return (
    <div
      className="fixed inset-0 z-10 flex items-start justify-center overflow-auto bg-black/60 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="confirm-dialog-title"
    >
      <div className="mt-8 w-full max-w-xl rounded-lg border border-line bg-surface p-6">
        <h2 className="mt-0 mb-2 text-lg font-semibold" id="confirm-dialog-title">
          {title}
        </h2>
        <p className="m-0 text-sm text-text-muted">{body}</p>
        {summary}
        {refusal === null ? null : <Banner title={refusal} tone="alert" />}
        {phrase === undefined ? null : (
          <div className="mt-4 flex flex-col gap-1">
            <label className="text-sm font-semibold" htmlFor="confirm-phrase">
              {phraseLabel ?? `Type ${phrase} to confirm`}
            </label>
            <input
              className={inputClass()}
              id="confirm-phrase"
              value={typed}
              onChange={(event) => setTyped(event.target.value)}
              // The words are the button's own label, drawn in the box so the phrase is never a guess.
              placeholder={phrase}
              aria-describedby="confirm-phrase-hint"
            />
            <span className="text-xs text-text-muted" id="confirm-phrase-hint">
              The words are the button&apos;s own label. Anything else leaves the button unavailable,
              and cancelling leaves everything exactly as it was.
            </span>
          </div>
        )}
        <div className="mt-6 flex flex-wrap gap-3">
          <Button variant="quiet" onClick={onCancel}>
            Cancel
          </Button>
          <Button
            variant={confirmSkin === "danger" ? "danger" : "primary"}
            disabled={pending || !ready}
            onClick={onConfirm}
          >
            {confirmLabel}
          </Button>
        </div>
      </div>
    </div>
  );
}

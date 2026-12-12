/**
 * One tag, as every screen of this area draws it: its name and its colour together (`TAG-R04`).
 *
 * `TAG-R04` with `SPD-R34` is why the dot is never the whole of it: a colour alone names no tag, so a
 * pill is the palette slot *and* the word, and the word is what a member reads. The settings screen
 * draws the pill alone; the editor's row and the split screen add the (x) that takes the tag off the
 * transaction, which is the one difference between them.
 *
 * The (x) carries the tag's own name in its accessible name (`TAG-R14`): *Remove the tag Horse*, so a
 * member who hears the row hears which tag each control would take off.
 */
import type { JSX } from "react";

import { colorToken } from "./wording";

export function TagPill({
  color,
  name,
  onRemove,
  removeLabel,
}: {
  color: string;
  name: string;
  /** `TAG-R10`, `TAG-R14`: the removal, offered only to a member who may make it. */
  onRemove?: () => void;
  /**
   * What the (x) is called, where taking the pill off does not take a tag off a transaction.
   *
   * The editor's own (x) removes a tag from the row and says so (`TAG-R14`); the review queue's bar
   * holds pills of a choice the press has not made yet, so its (x) takes the tag off the *bar* and
   * says that instead (`CAT-R25`, `TAG-R23`). One drawing, two sentences, because the two acts are
   * not the same act.
   */
  removeLabel?: string;
}): JSX.Element {
  return (
    <span
      role="listitem"
      className="inline-flex items-center gap-2 rounded-full border border-line-strong bg-surface-high px-2 py-0.5 text-xs"
    >
      <span
        aria-hidden="true"
        className="inline-block size-2.5 rounded-full"
        style={{ background: colorToken(color) }}
      />
      <span>{name}</span>
      {onRemove === undefined ? null : (
        <button
          type="button"
          aria-label={removeLabel ?? `Remove the tag ${name}`}
          onClick={onRemove}
          className="text-text-muted hover:text-alert"
        >
          &times;
        </button>
      )}
    </span>
  );
}

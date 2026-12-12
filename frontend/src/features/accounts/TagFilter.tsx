/**
 * The Tag dropdown of a filter bar (`TAG-R22`): one tag at a time, and the options follow the chosen
 * category.
 *
 * One component rather than two, because the list's bar and the account's *Recent transactions* bar
 * are the same bar with the same rule in it, and one bar is what makes a member's filter one habit on
 * both screens (`docs/mocks/phase-17-filters-and-tables/README.md`).
 *
 * The rule is the tags area's own reading of `TAG-R11`, `TAG-R13` and `TAG-R22`
 * (`features/tags/inScope`); this component draws what it hands back. Each option is the tag's name
 * and its colour together (`TAG-R04`, `SPD-R34`), and the two groups are the scopes: *Everywhere* for
 * the global tags, then a category's own name for the tags tied to it.
 *
 * **No hint stands under the control.** A sentence under one field makes that field taller than its
 * neighbours, and a bar whose fields are aligned to their feet then lifts the control above them —
 * the approved mock's own note, and the reason the sentence the request of 2026-12-12 took away must
 * not come back.
 */
import type { JSX } from "react";

import type { TagFacts } from "../../lib/api/tags";
import { Field, inputClass } from "../../components/ui/primitives";
import { tagChoiceGroups, tagChoiceWords } from "../tags/inScope";

export function TagFilter({
  id,
  chosenCategory,
  tags,
  value,
  onChange,
}: {
  id: string;
  /** The category the bar holds, as its own control holds it: a category's id, or none at all. */
  chosenCategory: string;
  /** The household's tags (`TAG-R06`), read once by the screen so it can drop a tag gone out of scope. */
  tags: TagFacts[];
  value: string;
  onChange: (tagId: string) => void;
}): JSX.Element {
  return (
    <Field label="Tag" htmlFor={id}>
      <select
        className={inputClass()}
        id={id}
        value={value}
        onChange={(event) => onChange(event.target.value)}
      >
        <option value="">Any tag</option>
        {tagChoiceGroups(tags, chosenCategory).map((group) => (
          <optgroup key={group.scope} label={group.scope}>
            {group.tags.map((tag) => (
              <option key={tag.id} value={tag.id}>
                {tagChoiceWords(tag)}
              </option>
            ))}
          </optgroup>
        ))}
      </select>
    </Field>
  );
}

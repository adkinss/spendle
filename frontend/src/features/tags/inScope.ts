/**
 * The tags a filter offers for a chosen category, and the word an option is drawn with.
 *
 * `TAG-R22` is the rule: the list is narrowable by one tag, and the filter offers the tags in scope
 * for the chosen category — the global tags and the tags tied to it — or every tag of the household
 * when no category is chosen. `TAG-R11` and `TAG-R13` are where *in scope* is defined: a tag is in
 * scope for a row when it is global or when it is a category tag of the row's own category. So a tag
 * tied to another category is offered by neither the picker nor the filter, and the two narrowings
 * cannot disagree.
 *
 * **Two choices the request did not settle, both read from `TAG-R11`.** A filter narrowed to *No
 * category* (`ACC-R33`) holds rows that carry no category, so it offers the global tags alone: no
 * category tag is in scope for a row that has no category, and offering one would name a tag the two
 * narrowings could never agree on. And a tag already chosen is dropped when the category is changed
 * to one that does not tie it, because a `<select>` whose value is not among its options draws a
 * different option than the one it holds — a bar reading *Any tag* while sending a tag would be a
 * screen lying about the filter it applied.
 *
 * The set itself is `GET /api/tags` (`TAG-R06`), the read the settings screen already makes, and its
 * own order is kept: the household's tags, by name (`TAG-R13`). The one group drawn first is
 * *Everywhere*, because a global tag is in scope for every category, and the approved
 * `docs/mocks/phase-17-filters-and-tables/transactions-filters.html` draws it first.
 */
import { NO_CATEGORY } from "../../lib/api/accounts";
import type { TagFacts } from "../../lib/api/tags";
import { colorWords, scopeWords } from "./wording";

/** One scope's tags, as a `<optgroup>` is drawn: the word for the scope, and the tags under it. */
export type TagChoiceGroup = { scope: string; tags: TagFacts[] };

/**
 * `TAG-R22`, `TAG-R11`: the tags a filter offers for the category chosen in the bar.
 *
 * `chosen` is the bar's own value: an empty word for *All categories*, `ACC-R36`'s word for holding
 * none (`NO_CATEGORY`), or a category's id.
 */
export function tagChoiceGroups(tags: TagFacts[], chosen: string): TagChoiceGroup[] {
  const offered =
    chosen === ""
      ? tags
      : tags.filter(
          (tag) =>
            tag.category_id === null || (chosen !== NO_CATEGORY && tag.category_id === chosen),
        );
  const groups: TagChoiceGroup[] = [];
  for (const tag of offered) {
    const scope = scopeWords(tag.category_name);
    const group = groups.find((one) => one.scope === scope);
    if (group === undefined) {
      groups.push({ scope, tags: [tag] });
    } else {
      group.tags.push(tag);
    }
  }
  const global = scopeWords(null);
  return [
    ...groups.filter((one) => one.scope === global),
    ...groups.filter((one) => one.scope !== global),
  ];
}

/**
 * `TAG-R22`: the tag a bar holds after its category changes — the same tag while it is still in
 * scope, and none when the new category does not tie it.
 */
export function tagAfterCategoryChange(tags: TagFacts[], chosen: string, held: string): string {
  const stillOffered = tagChoiceGroups(tags, chosen).some((group) =>
    group.tags.some((tag) => tag.id === held),
  );
  return stillOffered ? held : "";
}

/** `TAG-R04`, `SPD-R34`: an option is the tag's name and its colour together, because a `<select>` cannot draw a dot. */
export function tagChoiceWords(tag: TagFacts): string {
  return `${tag.name} (${colorWords(tag.color)})`;
}

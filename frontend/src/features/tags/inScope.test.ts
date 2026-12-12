/**
 * The tags a filter offers: which of them a chosen category puts in scope, and the word an option is
 * drawn with.
 *
 * `TAG-R22` is the rule under test — the filter offers the tags in scope for the chosen category, the
 * global tags and the tags tied to it, and every tag of the household when no category is chosen
 * (`TAG-R11`, `TAG-R13`). `TAG-R04` is the other: an option is the tag's name and its colour
 * together, because a colour alone names no tag (`SPD-R34`) and a `<select>` cannot draw a dot.
 *
 * The set itself is proved here because the money area's two bars share it; the choices as they are
 * drawn are proved where a member reads them
 * (`frontend/src/features/accounts/TransactionsScreen.test.tsx`, `TAG-S25`).
 */
import type { TagFacts } from "../../lib/api/tags";
import { tagChoiceGroups, tagChoiceWords } from "./inScope";

const DINING = "01a24cdf-73d2-7681-8774-2de9d7da3c1b";
const UTILITIES = "01a24cdf-73d2-7eb8-84d1-6a7c230d86fb";

/** The household's own tags as `GET /tags` answers them: by name, each with the scope it is tied to. */
const HORSE: TagFacts = {
  id: "tg-horse",
  name: "Horse",
  color: "chart-3",
  category_id: null,
  category_name: null,
  created_at: "2026-11-29T12:00:00+00:00",
};
const POWER: TagFacts = {
  id: "tg-power",
  name: "Power",
  color: "chart-7",
  category_id: UTILITIES,
  category_name: "Utilities",
  created_at: "2026-11-29T12:00:00+00:00",
};
const TAKEOUT: TagFacts = {
  id: "tg-takeout",
  name: "Takeout",
  color: "chart-6",
  category_id: DINING,
  category_name: "Dining",
  created_at: "2026-11-29T12:00:00+00:00",
};

const TAGS: TagFacts[] = [HORSE, POWER, TAKEOUT];

describe("the tags a filter offers", () => {
  it("TAG-R22 offers every tag while no category is chosen, each under the scope it is tied to", () => {
    expect(tagChoiceGroups(TAGS, "")).toEqual([
      { scope: "Everywhere", tags: [HORSE] },
      { scope: "Utilities", tags: [POWER] },
      { scope: "Dining", tags: [TAKEOUT] },
    ]);
  });

  it("TAG-S25 offers the global tags and the chosen category's own, and no tag of another", () => {
    // "Horse" is global and "Takeout" is tied to Dining; "Power" is tied to Utilities, whose rows
    // alone may carry it, so it is never offered while Dining is chosen.
    expect(tagChoiceGroups(TAGS, DINING)).toEqual([
      { scope: "Everywhere", tags: [HORSE] },
      { scope: "Dining", tags: [TAKEOUT] },
    ]);
  });

  it("TAG-R11 offers the global tags alone for a row that holds no category", () => {
    // A row with no category carries no category tag (`TAG-R11`), so offering one would name a tag
    // the two narrowings could never agree on.
    expect(tagChoiceGroups(TAGS, "none")).toEqual([{ scope: "Everywhere", tags: [HORSE] }]);
  });

  it("TAG-R04 draws an option as the tag's name and its colour together", () => {
    expect(tagChoiceWords(TAKEOUT)).toBe("Takeout (Amber)");
    expect(tagChoiceWords(HORSE)).toBe("Horse (Pink)");
  });
});

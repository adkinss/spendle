/**
 * The money area's category set: one list, and how a name and an id move between a screen and it.
 *
 * The three facts about naming test the function they always did — a stored id is named, no category
 * is a dash, and an id this list does not hold is shown as itself. They live here because the function
 * moved here when the set stopped being a constant and became the household's own read (`CAT-R01`):
 * the list is what makes a name, so the rule about names belongs with the list.
 */
import { categoryNameIn, type CategoryChoice } from "./categories";

/** The household's own categories, as `GET /categories` answers them (`CAT-R01`). */
const LIST: CategoryChoice[] = [
  { id: "01a24cdf-73d2-7eb8-84d1-6a7c230d86fb", name: "Utilities" },
  { id: "01a24cdf-73d2-7681-8774-2de9d7da3c1b", name: "Dining" },
];

describe("the category set", () => {
  it("names a stored category from the household's list, and an id it does not hold by the id", () => {
    expect(categoryNameIn(LIST, "01a24cdf-73d2-7eb8-84d1-6a7c230d86fb")).toBe("Utilities");
    expect(categoryNameIn(LIST, "01a24cdf-73d2-7681-8774-2de9d7da3c1b")).toBe("Dining");
    expect(categoryNameIn(LIST, null)).toBe("—");
    expect(categoryNameIn(LIST, "a-category-another-household-has")).toBe(
      "a-category-another-household-has",
    );
  });
});

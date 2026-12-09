/**
 * The guard that reads a screen, held to its own promises.
 *
 * `docs/amendments/000-vision-plain-words-second-pass.md` section 7: nothing on a screen may
 * carry a rule or a scenario number again, and `setup.ts` calls
 * `specNumbersOnScreen(document.body)` in its `afterEach` so that every screen any test mounts is
 * checked without a test per screen. This file holds that reading to what it says it reads, and to
 * what it must never mistake for a number.
 *
 * Every container here is built detached from `document.body` on purpose: a number left in the body
 * would be found by the hook of the suite's own setup, which is exactly what the last case proves,
 * and the rest of the file would then fail for a reason it did not mean to give.
 */
import { createElement } from "react";
import { render } from "@testing-library/react";

import { SPEC_FAMILIES, specNumbersOnScreen, textOnScreen } from "./visibleText";

function screen(html: string): HTMLElement {
  const container = document.createElement("div");
  container.innerHTML = html;
  return container;
}

function numbersIn(html: string): string[] {
  return specNumbersOnScreen(screen(html)).map((found) => found.number);
}

describe("what a screen says", () => {
  it("reads the text a member reads", () => {
    expect(textOnScreen(screen("<h1>Bills</h1><p>Due in 3 days</p>"))).toEqual([
      "Bills",
      "Due in 3 days",
    ]);
  });

  it("reads the attributes a screen reader reads", () => {
    const text = textOnScreen(
      screen(
        '<img alt="Spendle" src="/logo.png">' +
          '<input placeholder="Search the bills">' +
          '<button aria-label="Add a bill"></button>' +
          '<span title="Next month"></span>',
      ),
    );
    expect(text).toEqual(["Spendle", "Search the bills", "Add a bill", "Next month"]);
  });

  it("reads the text only a screen reader reads, because a member hears it", () => {
    expect(textOnScreen(screen('<span class="sr-only">Loading the bills</span>'))).toEqual([
      "Loading the bills",
    ]);
  });

  it("leaves out what is not on the screen", () => {
    const text = textOnScreen(
      screen(
        "<p hidden>Not this</p>" +
          '<p aria-hidden="true">Nor this</p>' +
          '<p style="display: none">Nor this either</p>' +
          '<p style="visibility: hidden">Nor this</p>' +
          "<script>const where = 'Nor this';</script>" +
          "<style>.a { color: red; }</style>" +
          "<template><p>Nor this</p></template>" +
          "<p>This</p>",
      ),
    );
    expect(text).toEqual(["This"]);
  });

  it("reads a container that is not in the document, which is how a test builds one", () => {
    const container = screen("<p>Committed this month</p>");
    expect(document.body.contains(container)).toBe(false);
    expect(textOnScreen(container)).toEqual(["Committed this month"]);
  });
});

describe("a rule number on a screen", () => {
  it("finds one in the text, with the element it was in and the words around it", () => {
    const found = specNumbersOnScreen(
      screen('<p class="note">Due in 3 days, which BIL-S18 says of a bill that is not late.</p>'),
    );
    expect(found).toHaveLength(1);
    expect(found[0]?.number).toBe("BIL-S18");
    expect(found[0]?.where).toBe("<p.note>");
    expect(found[0]?.around).toContain("Due in 3 days, which BIL-S18 says");
  });

  it("finds one in each attribute a screen reader reads", () => {
    expect(numbersIn('<button aria-label="Due today (BIL-S18)">+</button>')).toEqual(["BIL-S18"]);
    expect(numbersIn('<span title="Due today (BIL-S18)">+</span>')).toEqual(["BIL-S18"]);
    expect(numbersIn('<input placeholder="Search (ACC-R36)">')).toEqual(["ACC-R36"]);
    expect(numbersIn('<img alt="A chart (FCT-S04)" src="/a.png">')).toEqual(["FCT-S04"]);
  });

  it("finds one in the text only a screen reader reads", () => {
    expect(numbersIn('<span class="sr-only">Loading (INS-R04)</span>')).toEqual(["INS-R04"]);
  });

  it("finds nothing on a screen that says nothing of the kind", () => {
    expect(numbersIn("<h1>Bills</h1><p>Nothing is due in the next 30 days.</p>")).toEqual([]);
    expect(numbersIn('<button aria-label="Add a bill">+</button>')).toEqual([]);
  });

  it("is not fooled by an ordinary hyphenated word", () => {
    const ordinary = ["one-off", "e-mail", "T-shirt", "mid-2026", "thirty-hour", "the BIL-form"];
    for (const word of ordinary) {
      expect(numbersIn(`<p>${word}</p>`)).toEqual([]);
    }
  });

  it("wants the whole number: a family the specs define, a dash, R or S and two digits", () => {
    expect(numbersIn("<p>INS-R4</p>")).toEqual([]);
    expect(numbersIn("<p>INS-X04</p>")).toEqual([]);
    expect(numbersIn("<p>SPD-2026</p>")).toEqual([]);
    expect(numbersIn("<p>XYZ-R01</p>")).toEqual([]);
    expect(numbersIn("<p>INS-R04</p>")).toEqual(["INS-R04"]);
  });

  it("watches every family the specs define, and the list is the specs' own", () => {
    expect(SPEC_FAMILIES.length).toBeGreaterThan(11);
    for (const family of SPEC_FAMILIES) {
      expect(numbersIn(`<p>${family}-R01 with ${family}-S01</p>`)).toEqual([
        `${family}-R01`,
        `${family}-S01`,
      ]);
    }
  });

  it("reads the whole page, which is what the suite's own afterEach checks", () => {
    const { container } = render(createElement("p", null, "Committed this month (FCT-R05)"));
    expect(specNumbersOnScreen(document.body).map((found) => found.number)).toEqual(["FCT-R05"]);
    // Taken out of the body again, so the hook of `setup.ts` does not fail this file for the one
    // example that is meant to be found.
    container.remove();
  });
});


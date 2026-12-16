/**
 * What a screen really says, so a test can hold every screen to one promise: nothing a member reads
 * names a rule or a scenario of this project.
 *
 * `docs/amendments/000-vision-plain-words-second-pass.md` section 7 asks for two guards. This is
 * the first, and it is the cheap one: `specNumbersOnScreen` reads a mounted screen, and `setup.ts`
 * calls it in its `afterEach`, so every screen any test mounts is checked without a test per
 * screen. The second is `backend/tests/unit/test_plain_messages.py`, which reads the sources and
 * the mocks, where a file can be read as a file.
 *
 * A screen read here is a document in `jsdom`, which has no layout: what is hidden is decided by
 * the `hidden` attribute, `aria-hidden="true"` and an inline `display: none` or `visibility:
 * hidden`, never by a stylesheet's own rule. The text a screen reader alone reads -- the `sr-only`
 * spans this application puts on a loading line and on a control -- is read, because a member
 * hears it.
 */

/**
 * The families of rule and scenario number the specs define, read out of `specs/*.md` when this
 * file was written. `backend/tests/unit/test_plain_messages.py` holds this list to the specs' own,
 * so a family a later spec adds is watched the day it lands.
 */
export const SPEC_FAMILIES = [
  "ACC",
  "BIL",
  "CAT",
  "DSH",
  "FCT",
  "GST",
  "IDN",
  "INS",
  "LLM",
  "NAV",
  "OPS",
  "PLD",
  "PPL",
  "SPD",
  "SYN",
  "TAG",
  "VNM",
] as const;

/**
 * A rule or a scenario number of this project: `INS-R04`, `BIL-S18`, `SPD-S35`. Two to five
 * capitals from the list above, a dash, `R` or `S`, and two digits -- so an ordinary hyphenated
 * word, and a word that merely looks like one, are never caught.
 */
export const SPEC_NUMBER = new RegExp(`\\b(?:${SPEC_FAMILIES.join("|")})-[RS]\\d{2}\\b`, "g");

/** The attributes a screen reader reads, and which nothing a member reads may carry a number in. */
const ATTRIBUTES = ["aria-label", "title", "placeholder", "alt"] as const;

/** The elements whose text is code rather than something a member reads. */
const NOT_TEXT = ["SCRIPT", "STYLE", "TEMPLATE", "NOSCRIPT"];

/** One number found on a screen, and enough of its surroundings to open the right line. */
export type SpecNumber = {
  /** The number as the page wrote it, for example `BIL-S18`. */
  number: string;
  /** The element it was in, or the attribute of one, for example `title of <button.save>`. */
  where: string;
  /** The words around it, so a reader can find the sentence without opening the file. */
  around: string;
};

type Reading = { text: string; where: string };

function hidden(element: Element): boolean {
  if (element.hasAttribute("hidden")) return true;
  if (element.getAttribute("aria-hidden") === "true") return true;
  const style = (element as HTMLElement).style;
  return style !== undefined && (style.display === "none" || style.visibility === "hidden");
}

/** Whether an element, and everything above it, is something a member can read. */
function shown(element: Element): boolean {
  for (let node: Element | null = element; node !== null; node = node.parentElement) {
    if (NOT_TEXT.includes(node.tagName)) return false;
    if (hidden(node)) return false;
  }
  return true;
}

/** An element named for a failure: its tag, and its first class where it has one. */
function name(element: Element): string {
  const classes = element.className;
  const tag = element.tagName.toLowerCase();
  if (typeof classes !== "string" || classes.trim() === "") return `<${tag}>`;
  return `<${tag}.${classes.trim().split(/\s+/)[0]}>`;
}

function* readings(container: ParentNode): Generator<Reading> {
  const walker = document.createTreeWalker(container, NodeFilter.SHOW_TEXT);
  for (let node = walker.nextNode(); node !== null; node = walker.nextNode()) {
    const element = node.parentElement;
    if (element === null || !shown(element)) continue;
    const text = node.textContent?.trim();
    if (text) yield { text, where: name(element) };
  }
  const inside = [
    ...(container instanceof Element ? [container] : []),
    ...Array.from(container.querySelectorAll("*")),
  ];
  for (const element of inside) {
    if (!shown(element)) continue;
    for (const attribute of ATTRIBUTES) {
      const value = element.getAttribute(attribute);
      if (value?.trim()) yield { text: value, where: `${attribute} of ${name(element)}` };
    }
  }
}

/**
 * Every piece of text a member can read inside a container: the text nodes that are on the screen,
 * the text only a screen reader reads, and the `aria-label`, `title`, `placeholder` and `alt` of
 * everything inside it.
 */
export function textOnScreen(container: ParentNode): string[] {
  return [...readings(container)].map((reading) => reading.text);
}

/**
 * The rule and scenario numbers on a screen, each with the words around it and the element it was
 * in, so a failure says exactly where to look.
 */
export function specNumbersOnScreen(container: ParentNode): SpecNumber[] {
  const found: SpecNumber[] = [];
  for (const reading of readings(container)) {
    for (const match of reading.text.matchAll(SPEC_NUMBER)) {
      const at = match.index ?? 0;
      const from = Math.max(0, at - 40);
      const to = Math.min(reading.text.length, at + match[0].length + 40);
      found.push({
        number: match[0],
        where: reading.where,
        around: reading.text.slice(from, to).replace(/\s+/g, " ").trim(),
      });
    }
  }
  return found;
}

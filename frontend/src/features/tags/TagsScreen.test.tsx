/**
 * Settings → Categories → Tags: the set, the four acts on a tag, and the four states.
 *
 * Named after the requirements it exercises, like the categories and operations screens, because
 * `013`'s scenarios are named by the backend's own tests. `docs/mocks/phase-16-tags/settings-tags.html`
 * and `settings-tags-states.html` are the reference for what it looks like, and its decisions this
 * file holds are that a tag is drawn as a colour *and* a name everywhere it appears (`TAG-R04`,
 * `SPD-R34`), that a tag's scope is set when it is made and never moved (`TAG-R04`), that the set is
 * the read a delete is confirmed from — the row's own count is what the panel says (`TAG-R08`) — and
 * that a Viewer is offered the same set and none of the acts (`TAG-R07`).
 *
 * Two queries are scoped rather than global, and both are the mock's own arrangement: the page holds
 * two colour pickers when the New tag form is open, so the row's is the group named *Color* and the
 * form's is *Color of the new tag*; and the delete panel's own button is named *Delete*, exactly as
 * the approved page draws it, so a test reads it inside the panel it belongs to.
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { callsTo, stubApi } from "../../test/apiFake";
import { mountScreen } from "../../test/mount";
import { TagsScreen } from "./TagsScreen";

const SAM = {
  id: "m-1",
  login_name: "sam",
  display_name: "Sam Rivera",
  role: "OWNER",
  status: "ACTIVE",
  created_at: "2026-11-29T12:00:00+00:00",
};
const VIV = { ...SAM, id: "m-3", login_name: "viv", display_name: "Viv Okafor", role: "VIEWER" };

function viewer(member: typeof SAM) {
  return {
    household: {
      id: "h-1",
      name: "The Smiths",
      currency: "USD",
      time_zone: "UTC",
      created_at: "2026-11-29T12:00:00+00:00",
    },
    member,
    time_zone: "UTC",
  };
}

const DINING = {
  id: "c-dining",
  name: "Dining",
  kind: "EXPENSE",
  color: "chart-6",
  created_at: "2026-10-01T12:00:00+00:00",
};
const GROCERIES = {
  id: "c-groceries",
  name: "Groceries",
  kind: "EXPENSE",
  color: "chart-3",
  created_at: "2026-10-01T12:00:00+00:00",
};

/** `TAG-R01`, `TAG-R04`, `TAG-R08`: a global tag, and a tag tied to Dining, each with its count. */
const HORSE = {
  id: "tg-horse",
  name: "Horse",
  color: "chart-3",
  category_id: null,
  category_name: null,
  created_at: "2026-11-20T12:00:00+00:00",
  transactions: 3,
};
const TAKEOUT = {
  id: "tg-takeout",
  name: "Takeout",
  color: "chart-6",
  category_id: "c-dining",
  category_name: "Dining",
  created_at: "2026-11-21T12:00:00+00:00",
  transactions: 41,
};

/** The set as the API answers it, with a test's own overrides on top. */
function theSet(
  routes: Parameters<typeof stubApi>[0] = {},
  member: typeof SAM = SAM,
): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /me": { body: viewer(member) },
    "GET /tags": { body: { tags: [HORSE, TAKEOUT] } },
    "GET /categories": { body: { categories: [DINING, GROCERIES] } },
    ...routes,
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

/** The table row a tag is drawn in, which is where its scope, its count and its controls are. */
function rowOf(name: string): HTMLElement {
  return screen.getByText(name).closest("tr") as HTMLElement;
}


describe("the tags screen", () => {
  it("TAG-R06 TAG-R08 draws the set, every tag a name and a palette colour, with its count", async () => {
    theSet();
    mountScreen(<TagsScreen />);

    expect(await screen.findByText("Horse")).toBeDefined();
    const horse = rowOf("Horse");
    // `TAG-R04`, `SPD-R34`: the colour is the palette token the API named, and the name is beside it.
    expect(horse.querySelector("[style*='--color-chart-3']")).not.toBeNull();
    expect(within(horse).getByText("Everywhere")).toBeDefined();
    // `TAG-R08`: the count is on the row, which is the read a delete is confirmed from.
    expect(within(horse).getByText("3")).toBeDefined();

    const takeout = rowOf("Takeout");
    expect(takeout.querySelector("[style*='--color-chart-6']")).not.toBeNull();
    expect(within(takeout).getByText("Dining")).toBeDefined();
    expect(within(takeout).getByText("41")).toBeDefined();

    for (const heading of ["Tag", "Scope", "Transactions", "Actions"]) {
      expect(screen.getByRole("columnheader", { name: heading })).toBeDefined();
    }
    // The figures are the set's own: two tags, one of each scope, and the counts added up.
    expect(screen.getByText("2 of 200")).toBeDefined();
    expect(screen.getByText("Global")).toBeDefined();
    expect(screen.getByText("Tied to a category")).toBeDefined();
    expect(screen.getByText("44")).toBeDefined();
    // `TAG-R04`: the screen says out loud what a rename and a recolour do not move.
    expect(
      screen.getByText(
        "A rename and a recolor keep the scope of a tag. The name of a tag does not change when you rename its category.",
      ),
    ).toBeDefined();
  });

  it("TAG-R02 says what a name may hold, the one space included, where a tag is made", async () => {
    theSet();
    mountScreen(<TagsScreen />);
    await screen.findByText("Horse");

    // `TAG-R02`: the hint names the five kinds of character a name may hold and the one space between
    // two words, so a member is told what the rule allows before an act reads it
    // (`docs/amendments/013-tags-a-name-may-hold-spaces.md`).
    expect(
      screen.getByText(
        "A name has letters, digits, spaces, the underscore and the dash. Put one space between two words. It has 1 to 30 characters. Two tags of one household do not share a name.",
      ),
    ).toBeDefined();
  });

  it("TAG-R07 offers a Viewer the same set and none of the acts on it", async () => {
    theSet({}, VIV);
    mountScreen(<TagsScreen />);

    expect(await screen.findByText("Horse")).toBeDefined();
    expect(screen.getByText("41")).toBeDefined();
    expect(screen.queryByRole("button", { name: "Rename" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Recolor" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Delete" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Create the tag" })).toBeNull();
    expect(screen.queryByText("New tag")).toBeNull();
    expect(screen.getByText("You can read the tags, but not change them")).toBeDefined();
  });

  it("TAG-R01 TAG-R04 creates the tag the form was filled in with: its name, its scope and its colour", async () => {
    const api = theSet({
      "POST /tags": {
        status: 201,
        body: { tag: { ...TAKEOUT, id: "tg-takeaway", name: "Takeaway" } },
      },
    });
    mountScreen(<TagsScreen />);
    await screen.findByText("Horse");

    fireEvent.change(screen.getByLabelText("Name"), { target: { value: "Takeaway" } });
    fireEvent.change(screen.getByLabelText("Scope"), { target: { value: "c-dining" } });
    const picker = screen.getByRole("group", { name: "Color of the new tag" });
    fireEvent.click(within(picker).getByRole("button", { name: "Color Blue" }));
    fireEvent.click(screen.getByRole("button", { name: "Create the tag" }));

    await waitFor(() => {
      const [made] = callsTo(api.calls, "/tags").filter((call) => call.method === "POST");
      expect(made?.body).toEqual({ name: "Takeaway", color: "chart-4", category_id: "c-dining" });
    });
  });

  it("TAG-R04 leaves a tag global where the member chose Everywhere", async () => {
    const api = theSet({ "POST /tags": { status: 201, body: { tag: HORSE } } });
    mountScreen(<TagsScreen />);
    await screen.findByText("Horse");

    fireEvent.change(screen.getByLabelText("Name"), { target: { value: "Pony" } });
    expect(screen.getByRole("option", { name: "Everywhere — a global tag" })).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Create the tag" }));

    await waitFor(() => {
      const [made] = callsTo(api.calls, "/tags").filter((call) => call.method === "POST");
      expect(made?.body).toEqual({ name: "Pony", color: "chart-1", category_id: null });
    });
  });

  it("TAG-R02 refuses a name already taken, at the field the API named", async () => {
    theSet({
      "POST /tags": {
        status: 409,
        body: {
          error: {
            code: "duplicate_tag_name",
            message: "A tag named Horse is already here.",
            field: "name",
          },
        },
      },
    });
    mountScreen(<TagsScreen />);
    await screen.findByText("Horse");

    fireEvent.change(screen.getByLabelText("Name"), { target: { value: "horse" } });
    fireEvent.click(screen.getByRole("button", { name: "Create the tag" }));

    expect(await screen.findByText("A tag named Horse is already here.")).toBeDefined();
  });

  it("TAG-R05 carries the limit as a refusal of the whole form rather than of a field", async () => {
    theSet({
      "POST /tags": {
        status: 400,
        body: {
          error: {
            code: "tag_limit_reached",
            message: "A household holds 200 tags, and this one holds 200.",
          },
        },
      },
    });
    mountScreen(<TagsScreen />);
    await screen.findByText("Horse");

    fireEvent.change(screen.getByLabelText("Name"), { target: { value: "Pony" } });
    fireEvent.click(screen.getByRole("button", { name: "Create the tag" }));

    expect(
      await screen.findByText("A household holds 200 tags, and this one holds 200."),
    ).toBeDefined();
  });

  it("TAG-R05 names the limit where the household already holds 200 tags", async () => {
    const full = Array.from({ length: 200 }, (_one, index) => ({
      ...HORSE,
      id: `tg-${String(index)}`,
      name: `Tag ${String(index)}`,
      transactions: 0,
    }));
    theSet({ "GET /tags": { body: { tags: full } } });
    mountScreen(<TagsScreen />);

    expect(await screen.findByText("Tag 0")).toBeDefined();
    expect(screen.getByText("A household holds 200 tags")).toBeDefined();
    expect(
      screen.getByText("Delete a tag that you no longer use before you make another tag."),
    ).toBeDefined();
    // The form is not offered at all: a member is never shown an act that is refused.
    expect(screen.queryByRole("button", { name: "Create the tag" })).toBeNull();
  });

  it("TAG-R04 renames a tag without moving its scope, and says so before it is pressed", async () => {
    const api = theSet({
      "POST /tags/tg-horse/rename": { body: { tag: { ...HORSE, name: "Pony" } } },
    });
    mountScreen(<TagsScreen />);
    await screen.findByText("Horse");

    fireEvent.click(within(rowOf("Horse")).getByRole("button", { name: "Rename" }));
    expect(screen.getByText("The scope stays Everywhere. The tag's colour stays Pink.")).toBeDefined();
    fireEvent.change(screen.getByLabelText("Rename Horse"), { target: { value: "Pony" } });
    fireEvent.click(screen.getByRole("button", { name: "Save the name" }));

    await waitFor(() => {
      const [renamed] = callsTo(api.calls, "/tags/tg-horse/rename");
      expect(renamed?.body).toEqual({ name: "Pony" });
    });
  });

  it("TAG-R03 recolours with a colour from the palette, named as the token it is", async () => {
    const api = theSet({
      "POST /tags/tg-horse/recolor": { body: { tag: { ...HORSE, color: "chart-7" } } },
    });
    mountScreen(<TagsScreen />);
    await screen.findByText("Horse");

    fireEvent.click(within(rowOf("Horse")).getByRole("button", { name: "Recolor" }));
    // Two pickers are on the page at once — the row's and the new-tag form's — so the row's is the one
    // named "Color" and the form's is "Color of the new tag".
    const picker = screen.getByRole("group", { name: "Color" });
    fireEvent.click(within(picker).getByRole("button", { name: "Color Teal" }));
    fireEvent.click(screen.getByRole("button", { name: "Save the color" }));

    await waitFor(() => {
      const [changed] = callsTo(api.calls, "/tags/tg-horse/recolor");
      expect(changed?.body).toEqual({ color: "chart-7" });
    });
  });

  it("TAG-R08 says what a delete removes before the member presses it, and changes nothing yet", async () => {
    const api = theSet();
    mountScreen(<TagsScreen />);
    await screen.findByText("Takeout");

    fireEvent.click(within(rowOf("Takeout")).getByRole("button", { name: "Delete" }));

    expect(screen.getByText("Delete the tag Takeout?")).toBeDefined();
    expect(
      screen.getByText(
        "The tag comes off 41 transactions. Spendle keeps the transactions and all their other tags.",
      ),
    ).toBeDefined();
    // `TAG-R08`: the count is the row's own, so nothing is read a second time, and nothing has changed.
    expect(callsTo(api.calls, "/tags/tg-takeout").length).toBe(0);
  });

  it("TAG-R08 sends the delete to the tag's own path where the member confirms it", async () => {
    const api = theSet({ "DELETE /tags/tg-takeout": { status: 204 } });
    mountScreen(<TagsScreen />);
    await screen.findByText("Takeout");

    fireEvent.click(within(rowOf("Takeout")).getByRole("button", { name: "Delete" }));
    const panel = screen.getByText("Delete the tag Takeout?").closest("div") as HTMLElement;
    fireEvent.click(within(panel).getByRole("button", { name: "Delete" }));

    await waitFor(() => {
      const [removed] = callsTo(api.calls, "/tags/tg-takeout");
      expect(removed?.method).toBe("DELETE");
      expect(removed?.body).toBeUndefined();
    });
  });

  it("TAG-R01 TAG-R06 says so when the household holds no tag yet", async () => {
    theSet({ "GET /tags": { body: { tags: [] } } });
    mountScreen(<TagsScreen />);

    expect(await screen.findByText("No tags yet")).toBeDefined();
    expect(
      screen.getByText(
        "A tag is a word that you put on a transaction. A transaction can have its category and many tags. Make a tag here. Then add it on the screen of a transaction.",
      ),
    ).toBeDefined();
    expect(screen.getByText("0 of 200")).toBeDefined();
  });

  it("shows a failed read as a banner and offers to try it again", async () => {
    theSet({
      "GET /tags": {
        status: 500,
        body: { error: { code: "boom", message: "The tags could not be read." } },
      },
    });
    mountScreen(<TagsScreen />);

    expect(await screen.findByText("Couldn't load tags.")).toBeDefined();
    expect(screen.getByRole("button", { name: "Try again" })).toBeDefined();
  });

  it("draws the new-tag row with every title on one line and every control in one band", async () => {
    theSet();
    mountScreen(<TagsScreen />);
    await screen.findByText("Horse");

    // No requirement covers where a control sits, and jsdom lays nothing out, so this holds the
    // *cause* of the row standing level — `docs/mocks/phase-16-tags/settings-tags-states.png` holds
    // the pixels. Laid out from the top rather than from the bottom, the three titles stand on one
    // line whatever stands under a control; and the boxes, the swatches and the button all stand in a
    // band as tall as an input, so the three controls share one line under those titles.
    const create = screen.getByRole("button", { name: "Create the tag" });
    const form = create.closest("form") as HTMLElement;
    expect(form.className).toContain("items-start");
    expect(form.className).not.toContain("items-end");
    for (const name of ["Name", "Scope", "Color"]) {
      const title = within(form).getByText(name);
      const field = title.parentElement as HTMLElement;
      expect(field.firstElementChild).toBe(title);
      expect(field.className).toContain("flex-col");
    }
    const swatches = screen.getByRole("group", { name: "Color of the new tag" })
      .parentElement as HTMLElement;
    const actions = create.parentElement as HTMLElement;
    expect(swatches.className).toContain("min-h-[2.625rem]");
    expect(actions.className).toContain("min-h-[2.625rem]");
    expect(actions.className).toContain("pt-6");
  });
});



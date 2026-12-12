/**
 * The Tags row of one transaction: `TAG-R09` to `TAG-R17`.
 *
 * `docs/mocks/phase-16-tags/transaction-edit.html`, `tags-states.html` and `tags-confirmations.html`
 * are the reference, and the decisions this file holds are theirs: a tag is drawn as its name *and*
 * its colour (`TAG-R04`, `SPD-R34`), the picker offers the tags in scope that the row does not carry,
 * by name (`TAG-R13`), *Add Tag* waits for a choice and then applies at once, a removal asks first and
 * names the tag (`TAG-R14`), a Viewer reads the pills and is offered nothing that changes them
 * (`TAG-R10`), and the read a category change is confirmed from names the tags it would take off
 * (`TAG-R15`).
 *
 * **Two reads, and each is one question.** The picker is read against the row *as it stands*, which is
 * the rule the add itself is read by (`TAG-R13`, `TAG-S14`: `POST` decides scope from the stored row,
 * so a picker that followed an unsaved category would offer a tag the act refuses). The confirmation is
 * the one read that names the category the form holds but has not saved (`TAG-R15`, `TAG-S19`), and it
 * is asked only when that category would change. The whole of it is in `TagRow.tsx`.
 *
 * Named after the requirements rather than the scenarios, like the tags screen's own file, because
 * `013`'s scenarios are named by the backend's tests (`backend/tests/integration/tags/`).
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { callsTo, stubApi } from "../../test/apiFake";
import { mountScreen } from "../../test/mount";
import { TagRow } from "./TagRow";

/** `TAG-R04`: one tag as a pill draws it, which is the name and the palette colour together. */
const HORSE = { id: "tg-horse", name: "Horse", color: "chart-3" };
const STREAMING = { id: "tg-streaming", name: "Streaming", color: "chart-2" };
const TAKEOUT = { id: "tg-takeout", name: "Takeout", color: "chart-6" };

/** The row `transaction-edit.html` draws: counted in Dining, carrying Horse and Streaming. */
const THE_ROW: {
  id: string;
  description: string;
  category_id: string | null;
  category_name: string | null;
} = {
  id: "t-1",
  description: "Northfield Coffee Roasters",
  category_id: "c-dining",
  category_name: "Dining",
};

/**
 * The row's own read, and the one a category change is confirmed from.
 *
 * The picker's read names no category, and the confirmation's names one — so the stub answers each as
 * the API does: a named category takes the tag that category does not tie off the row (`TAG-R15`), and
 * the row's own read says nothing would come off it.
 */
function theRow(routes: Parameters<typeof stubApi>[0] = {}): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /transactions/t-1/tags": (call) => ({
      body: {
        transaction_id: "t-1",
        tags: [HORSE, STREAMING],
        addable: [TAKEOUT],
        coming_off: call.query.get("category_id") === null ? [] : [TAKEOUT],
      },
    }),
    ...routes,
  });
}

function theEditor(
  callbacks: {
    onComingOff?: (tags: { id: string; name: string; color: string }[]) => void;
    mayWrite?: boolean;
    categoryId?: string;
    row?: typeof THE_ROW;
  } = {},
): ReturnType<typeof mountScreen> {
  return mountScreen(
    <TagRow
      row={callbacks.row ?? THE_ROW}
      categoryId={callbacks.categoryId ?? THE_ROW.category_id ?? ""}
      mayWrite={callbacks.mayWrite ?? true}
      onComingOff={callbacks.onComingOff ?? (() => undefined)}
    />,
    { route: "/transactions/:transactionId/edit", at: "/transactions/t-1/edit" },
  );
}

/** The pills the row carries, which is the list the mock draws beside the category. */
async function thePills(): Promise<HTMLElement> {
  return await screen.findByRole("list", { name: "Assigned Tags" });
}

/** The words the read was asked with: nothing when it names no category, and the word when it does. */
function theWordsAsked(api: { calls: Parameters<typeof callsTo>[0] }): (string | null)[] {
  return callsTo(api.calls, "/transactions/t-1/tags").map((call) => call.query.get("category_id"));
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the tags of a transaction", () => {
  it("TAG-R13 TAG-R04 offers the tags in scope by name and colour, and Add Tag waits for a choice", async () => {
    theRow();
    theEditor();

    // `TAG-R13`: the picker offers the tags in scope that the row does not carry, each by name and
    // colour together -- the colour is a word, not a swatch a member has to know (`TAG-R04`).
    expect(await screen.findByRole("option", { name: "Takeout (Amber)" })).toBeDefined();
    expect(screen.queryByRole("option", { name: /Horse/ })).toBeNull();
    // The button waits for a tag, and the hint under it says so (`tags-states.html`).
    expect((screen.getByRole("button", { name: "Add Tag" }) as HTMLButtonElement).disabled).toBe(true);
    expect(screen.getByText(/Add Tag is not available until you choose a tag\./)).toBeDefined();

    // Once a tag is chosen the hint is the picker's own scope, and the button is live.
    fireEvent.change(screen.getByLabelText("Tags (optional)"), { target: { value: "tg-takeout" } });
    expect((screen.getByRole("button", { name: "Add Tag" }) as HTMLButtonElement).disabled).toBe(
      false,
    );
    expect(
      screen.getByText(/The picker shows the global tags and the tags of Dining\./),
    ).toBeDefined();
  });

  it("TAG-R13 draws the picker above the pills, filling its column with Add Tag at its end", async () => {
    theRow();
    theEditor();

    const picker = await screen.findByLabelText("Tags (optional)");
    const pills = await screen.findByRole("list", { name: "Assigned Tags" });
    // `transaction-edit.html`: the picker stands between the note and the pills, so it comes first —
    // the arrangement the user asked for on 2026-12-12 (`013-tags-a-name-may-hold-spaces.md` §4).
    expect(
      picker.compareDocumentPosition(pills) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();

    // The picker fills the column and *Add Tag* stands at its right end: the box takes the room the
    // button leaves, which is the row `tags.css`'s `.tag-add` draws.
    const room = picker.parentElement;
    expect(picker.className).toContain("flex-1");
    expect(picker.className).toContain("min-w-0");
    expect(room?.className).toContain("items-stretch");
    expect(room?.lastElementChild?.textContent).toBe("Add Tag");
  });

  it("TAG-R13 reads the picker against the row as it stands, and asks nothing else", async () => {
    const api = theRow();
    theEditor();

    await screen.findByRole("option", { name: "Takeout (Amber)" });
    // The form's category is the row's own, so one read answers the whole row, and it names no
    // category: `TAG-S14`'s read is the row's, and the act that adds a tag is read the same way.
    expect(theWordsAsked(api)).toEqual([null]);
  });

  it("TAG-R15 names the tags the form's category would take off, and asks only when it changes", async () => {
    const onComingOff = vi.fn();
    const api = theRow();
    theEditor({ categoryId: "c-groceries", onComingOff });

    // `TAG-S19`: the read that would change the category is answered, and it names the tags the act
    // would remove -- and nothing has changed yet, because asking writes nothing.
    await waitFor(() => {
      expect(onComingOff).toHaveBeenCalledWith([TAKEOUT]);
    });
    expect(theWordsAsked(api)).toEqual([null, "c-groceries"]);
    expect(within(await thePills()).queryByText("Takeout")).toBeNull();
  });

  it("TAG-R15 asks about no category at all when the form holds none", async () => {
    const onComingOff = vi.fn();
    const api = theRow();
    theEditor({ categoryId: "", onComingOff });

    // `TAG-R15`: clearing the category takes every tag a category ties off the row, and *No category*
    // is `ACC-R36`'s own word for it -- the word the list's filter sends for the rows carrying none.
    await waitFor(() => {
      expect(onComingOff).toHaveBeenCalledWith([TAKEOUT]);
    });
    expect(theWordsAsked(api)).toEqual([null, "none"]);
  });

  it("TAG-R13 a row with no category offers only the global tags and says which they are", async () => {
    theRow();
    theEditor({
      row: { ...THE_ROW, category_id: null, category_name: null },
      categoryId: "",
    });

    expect(await screen.findByRole("option", { name: "Takeout (Amber)" })).toBeDefined();
    fireEvent.change(screen.getByLabelText("Tags (optional)"), { target: { value: "tg-takeout" } });
    expect(
      screen.getByText(/This picker shows only the global tags\. The transaction has no category/),
    ).toBeDefined();
  });

  it("TAG-R09 adds the chosen tag and redraws the row from the answer", async () => {
    // The row the API answers with once the tag has landed: it carries it, and the picker is empty.
    let added = false;
    const api = theRow({
      "GET /transactions/t-1/tags": () => ({
        body: {
          transaction_id: "t-1",
          tags: added ? [HORSE, STREAMING, TAKEOUT] : [HORSE, STREAMING],
          addable: added ? [] : [TAKEOUT],
          coming_off: [],
        },
      }),
      "POST /transactions/t-1/tags": () => {
        added = true;
        return {
          status: 201,
          body: {
            transaction_id: "t-1",
            tags: [HORSE, STREAMING, TAKEOUT],
            addable: [],
            coming_off: [],
          },
        };
      },
    });
    theEditor();

    await screen.findByRole("option", { name: "Takeout (Amber)" });
    expect(within(await thePills()).queryByText("Takeout")).toBeNull();

    fireEvent.change(screen.getByLabelText("Tags (optional)"), { target: { value: "tg-takeout" } });
    fireEvent.click(screen.getByRole("button", { name: "Add Tag" }));

    await waitFor(() => {
      const [added] = callsTo(api.calls, "/transactions/t-1/tags").filter(
        (call) => call.method === "POST",
      );
      expect(added?.body).toEqual({ tag_id: "tg-takeout" });
    });
    // `TAG-R13`: the tag it just added leaves the picker, and the pill is on the row.
    expect(await within(await thePills()).findByText("Takeout")).toBeDefined();
    await waitFor(() => {
      expect(screen.queryByRole("option", { name: "Takeout (Amber)" })).toBeNull();
    });
  });

  it("TAG-R09 says the API's own words when it refuses the add, and keeps the row as it was", async () => {
    theRow({
      "POST /transactions/t-1/tags": {
        status: 422,
        body: {
          error: {
            code: "too_many_tags_on_a_transaction",
            message: "A transaction holds at most 20 tags.",
          },
        },
      },
    });
    theEditor();

    await screen.findByRole("option", { name: "Takeout (Amber)" });
    fireEvent.change(screen.getByLabelText("Tags (optional)"), { target: { value: "tg-takeout" } });
    fireEvent.click(screen.getByRole("button", { name: "Add Tag" }));

    // A refusal a member can act on keeps its own sentence (`000-vision-plain-words-second-pass.md`).
    expect(await screen.findByText("A transaction holds at most 20 tags.")).toBeDefined();
    expect(within(await thePills()).queryByText("Takeout")).toBeNull();
  });


  it("TAG-R14 asks before a tag comes off, names it, and sends nothing until the press", async () => {
    const api = theRow({ "DELETE /transactions/t-1/tags/tg-horse": { status: 204 } });
    theEditor();

    await within(await thePills()).findByText("Horse");
    fireEvent.click(screen.getByRole("button", { name: "Remove the tag Horse" }));

    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByText("Remove the tag Horse?")).toBeDefined();
    // `TAG-R14`: the sentence says what changes, and it names the row the tag comes off.
    expect(within(dialog).getByText(/Northfield Coffee Roasters/)).toBeDefined();
    expect(within(dialog).getByText(/Spendle keeps the tag\./)).toBeDefined();
    expect(
      callsTo(api.calls, "/transactions/t-1/tags/tg-horse").filter(
        (call) => call.method === "DELETE",
      ),
    ).toHaveLength(0);

    fireEvent.click(within(dialog).getByRole("button", { name: "Remove the tag" }));
    await waitFor(() => {
      expect(
        callsTo(api.calls, "/transactions/t-1/tags/tg-horse").filter(
          (call) => call.method === "DELETE",
        ),
      ).toHaveLength(1);
    });
  });

  it("TAG-R14 leaves the row alone when the removal is cancelled", async () => {
    const api = theRow({ "DELETE /transactions/t-1/tags/tg-horse": { status: 204 } });
    theEditor();

    await within(await thePills()).findByText("Horse");
    fireEvent.click(screen.getByRole("button", { name: "Remove the tag Horse" }));
    fireEvent.click(
      within(await screen.findByRole("dialog")).getByRole("button", { name: "Cancel" }),
    );

    await waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    expect(callsTo(api.calls, "/transactions/t-1/tags/tg-horse")).toHaveLength(0);
  });

  it("TAG-R10 a Viewer reads the pills and is offered no picker and no removal", async () => {
    theRow();
    theEditor({ mayWrite: false });

    expect(await within(await thePills()).findByText("Horse")).toBeDefined();
    expect(within(await thePills()).getByText("Streaming")).toBeDefined();
    expect(screen.queryByLabelText("Tags (optional)")).toBeNull();
    expect(screen.queryByRole("button", { name: "Add Tag" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Remove the tag Horse" })).toBeNull();
    expect(screen.getByText(/Your role lets you read the tags of a transaction\./)).toBeDefined();
  });



  it("TAG-R09 a row carrying no tag says No tags assigned", async () => {
    theRow({
      "GET /transactions/t-1/tags": {
        body: { transaction_id: "t-1", tags: [], addable: [HORSE], coming_off: [] },
      },
    });
    theEditor();

    expect(await screen.findByText("No tags assigned")).toBeDefined();
  });

  it("shows a failed read as one banner, and offers to read it again", async () => {
    let reads = 0;
    theRow({
      "GET /transactions/t-1/tags": () => {
        reads += 1;
        return reads === 1
          ? {
              status: 503,
              body: { error: { code: "unavailable", message: "Spendle is not ready." } },
            }
          : { body: { transaction_id: "t-1", tags: [HORSE], addable: [], coming_off: [] } };
      },
    });
    theEditor();

    expect(await screen.findByText("The tags could not be read")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));

    expect(await within(await thePills()).findByText("Horse")).toBeDefined();
  });
});

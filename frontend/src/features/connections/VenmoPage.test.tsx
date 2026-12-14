/**
 * The Venmo page: the one way a Venmo connection is made.
 *
 * `docs/mocks/phase-24-venmo/add-venmo.html` is the approved drawing, and its decisions are what this
 * file is held to: Venmo has one way in and no other (`VNM-R01`), so the page asks for a name alone and
 * offers **Add** — there is no credential field, because there is nothing to sync with and no call for
 * Spendle to make; the three steps say what happens after Add, in Venmo's own words for its statements;
 * a name left empty is named Venmo by the server (`SYN-R07`); and when Venmo holds its own five
 * connections the page says so and offers no form (`SYN-R55`, `SYN-R06`).
 *
 * What only this page can be held to is the one call its form sends, the field it sends, and where it
 * goes when the call lands: whether a sixth connection is refused is the server's (`VNM-S02`), and its
 * words are printed as they arrive.
 *
 * `SYN-R55`'s page half — the tile the box draws, and the third act of a Venmo row — is
 * `ConnectionsScreen.test.tsx`'s. What is here is the address the Venmo tile opens, asserted against
 * the route table, so a tile and a page cannot drift apart.
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import type { ConnectionFacts, ConnectionState, ConnectionWay } from "../../lib/api/connections";
import { callsTo, stubApi } from "../../test/apiFake";
import { mount, mountScreen } from "../../test/mount";
import { VenmoPage } from "./VenmoPage";
import { connectionsRoutes } from "./routes";
import { VENMO } from "./services";

const SAM = {
  id: "m-1",
  login_name: "sam",
  display_name: "Sam Rivera",
  role: "OWNER",
  status: "ACTIVE",
  created_at: "2026-11-03T12:00:00+00:00",
};
const ALEX = { ...SAM, id: "m-2", login_name: "alex", display_name: "Alex Chen" };
const VIEWER = {
  household: {
    id: "h-1",
    name: "The Smiths",
    currency: "USD",
    time_zone: "UTC",
    sync_hour: 6,
    created_at: "2026-11-03T12:00:00+00:00",
  },
  member: SAM,
  time_zone: "UTC",
};

/** `SYN-R55`: the service's own page, which is the address its tile opens. */
const THE_PAGE = "/settings/connections/new/venmo";

/** One Venmo connection, as the list answers with it (`SYN-R07`, `SYN-R53`, `SYN-R58`). */
function connection(facts: {
  id: string;
  name: string;
  state?: ConnectionState;
  way?: ConnectionWay;
  owner?: string;
}): ConnectionFacts {
  return {
    id: facts.id,
    name: facts.name,
    service: "VENMO",
    // `VNM-R01`: a Venmo connection reads by file and by nothing else, and `SYN-R58` sets the way
    // once, when the connection is made.
    way: facts.way ?? "FILE",
    state: facts.state ?? "ACTIVE",
    state_text: "This connection has no problems. Import a statement from Venmo each month.",
    created_by_member_id: facts.owner ?? SAM.id,
    created_at: "2026-10-06T08:30:00+00:00",
    last_successful_sync_at: "2026-11-02T19:12:00+00:00",
    last_attempt_at: "2026-11-02T19:12:00+00:00",
    last_attempt_outcome: "SUCCEEDED",
  };
}

/** The drawing's own example: two Venmo connections by file, of Venmo's five. */
const TWO = [
  connection({ id: "c-1", name: "Alex's Venmo", owner: ALEX.id }),
  connection({ id: "c-2", name: "Sam's Venmo" }),
];

/** `VNM-S02`: Venmo's whole number of five, which is what the page counts before it offers a form. */
const FIVE = [
  connection({ id: "c-1", name: "Alex's Venmo", owner: ALEX.id }),
  connection({ id: "c-2", name: "Sam's Venmo" }),
  connection({ id: "c-3", name: "The joint Venmo" }),
  connection({ id: "c-4", name: "Alex's other Venmo", owner: ALEX.id }),
  connection({ id: "c-5", name: "The old Venmo" }),
];

/** The connection the form made, which is what the act answers with (`VNM-R01`). */
const MADE = connection({ id: "c-9", name: "Alex's Venmo", owner: ALEX.id });

function theApi(routes: Parameters<typeof stubApi>[0] = {}): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /me": { body: VIEWER },
    // `SYN-R06`: the page counts Venmo's own live connections, which is the same read the box makes.
    "GET /connections": { body: { connections: TWO } },
    ...routes,
  });
}

/** The page at its own address, with the router's own parameters (`SYN-R55`). */
function thePage(): ReturnType<typeof mountScreen> {
  return mountScreen(<VenmoPage />, { at: THE_PAGE, route: THE_PAGE });
}

/** The page's one way, found by its own title — the drawing labels it (`VNM-R01`). */
async function theWay(title: string): Promise<HTMLElement> {
  // The way stands once the read that counts Venmo's connections has answered, so a test waits for it
  // rather than reading the page's loading shapes.
  return await screen.findByRole("region", { name: title });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the Venmo page", () => {
  it("VNM-R01 SYN-R55 draws the one way, its three steps in Venmo's own words, and its count", async () => {
    theApi();
    thePage();

    // The page's own words, and the one way `VNM-R01` allows: a Venmo connection is made by file and by
    // nothing else, so there is no second panel beside this one.
    expect(await screen.findByRole("heading", { name: "Add Venmo" })).toBeDefined();
    expect(
      screen.getByText("Spendle reads your Venmo statements. Spendle does not move money."),
    ).toBeDefined();

    const way = await theWay("Import Venmo statements");
    expect(
      within(way).getByText(
        "Use this for a personal Venmo account. You download a statement from Venmo."
          + " Spendle reads the statement.",
      ),
    ).toBeDefined();
    // `VNM-R04`: one file is one calendar month, which is what the third step says and where Venmo keeps
    // the file.
    for (const step of ["Add the connection", "Select the account", "Import a statement"]) {
      expect(within(way).getByRole("heading", { name: step })).toBeDefined();
    }
    expect(
      within(way).getByText(
        "In Venmo, open Statements and select a month. Then select Download CSV."
          + " One file contains one month.",
      ),
    ).toBeDefined();
    // `VNM-R01`: no credential field, because a Venmo connection holds none and calls nothing.
    expect(within(way).queryByLabelText("Client ID")).toBeNull();
    expect(within(way).queryByLabelText("Secret")).toBeNull();
    expect(within(way).queryByLabelText("Setup token")).toBeNull();
    expect(within(way).getByRole("button", { name: "Add" })).toBeDefined();

    // `SYN-R06`: the side panel counts Venmo's own live connections against its own number, and says
    // that nothing is scheduled (`VNM-R03`).
    expect(screen.getByText("2 of 5 in use")).toBeDefined();
    expect(screen.getByText("Never. You import a statement each month.")).toBeDefined();
    expect(
      screen.getByText(
        "Venmo gives Spendle no access to your account. A statement is the only source.",
      ),
    ).toBeDefined();
    // The way out of the form is the list the page was opened from.
    expect(screen.getByRole("link", { name: "Cancel" }).getAttribute("href")).toBe(
      "/settings/connections",
    );
  });

  it("VNM-S01 VNM-R01 makes a connection by file from a name alone, and lands on Edit", async () => {
    const api = theApi({ "POST /connections/venmo": { body: { connection: MADE } } });
    mount(
      [
        { path: THE_PAGE, element: <VenmoPage /> },
        {
          path: "/settings/connections/:connectionId/edit",
          element: <p>the connection&apos;s Edit page</p>,
        },
        { path: "*", element: <span /> },
      ],
      { at: THE_PAGE },
    );

    const way = await theWay("Import Venmo statements");
    fireEvent.change(await within(way).findByLabelText("Name"), {
      target: { value: "Alex's Venmo" },
    });
    fireEvent.click(within(way).getByRole("button", { name: "Add" }));

    // `VNM-R01`: one call, carrying the name the member typed and nothing else — no token, no client ID,
    // no secret, because a Venmo connection holds no credential at all.
    await waitFor(() => {
      expect(callsTo(api.calls, "/connections/venmo").length).toBe(1);
    });
    expect(callsTo(api.calls, "/connections/venmo")[0]?.body).toEqual({ name: "Alex's Venmo" });
    expect(callsTo(api.calls, "/connections/paypal/sync").length).toBe(0);
    // `SYN-R55`: the act lands on the new connection's Edit page, where its account is chosen
    // (`VNM-R02`).
    expect(await screen.findByText("the connection's Edit page")).toBeDefined();
  });

  it("VNM-R01 SYN-R07 leaves the name out when the member types none, and says what names it", async () => {
    const api = theApi({ "POST /connections/venmo": { body: { connection: MADE } } });
    thePage();

    const way = await theWay("Import Venmo statements");
    // `SYN-R07`: the field is optional, and the drawing says what Spendle uses instead.
    expect(
      within(way).getByText("You can leave this empty. Then Spendle uses the name Venmo."),
    ).toBeDefined();

    fireEvent.click(await within(way).findByRole("button", { name: "Add" }));

    await waitFor(() => {
      expect(callsTo(api.calls, "/connections/venmo").length).toBe(1);
    });
    // An empty name is left out rather than sent as an empty string, so the server names the connection.
    expect(callsTo(api.calls, "/connections/venmo")[0]?.body).toEqual({});
  });

  it("VNM-S02 SYN-R06 counts Venmo's own five, and says so when all five are in use", async () => {
    theApi({ "GET /connections": { body: { connections: FIVE } } });
    thePage();

    // `SYN-R55`, `SYN-R06`: the page says Venmo holds its number, counts what it holds, and offers no
    // form at all.
    expect(await screen.findByText("All 5 Venmo connections are in use")).toBeDefined();
    expect(
      screen.getByText("Disconnect a connection that you do not use. Then you can add a new one."),
    ).toBeDefined();
    expect(screen.getByText("5 of 5 in use")).toBeDefined();
    expect(screen.queryByLabelText("Name")).toBeNull();
    expect(screen.queryByRole("button", { name: "Add" })).toBeNull();
  });

  it("SYN-R55 SYN-R06 gives a disconnected Venmo connection no place in the count", async () => {
    // `SYN-R06`: a `DISCONNECTED` connection holds no credential and reaches nothing, so it does not
    // count against Venmo's five — the tile and the page read one number (`liveCountOf`).
    theApi({
      "GET /connections": {
        body: {
          connections: [connection({ id: "c-1", name: "The old Venmo", state: "DISCONNECTED" })],
        },
      },
    });
    thePage();

    expect(await screen.findByText("0 of 5 in use")).toBeDefined();
    expect(await screen.findByRole("button", { name: "Add" })).toBeDefined();
  });

  it("SYN-R55 shows the server's own refusal when Venmo fills up behind the form", async () => {
    theApi({
      "POST /connections/venmo": {
        status: 409,
        body: {
          error: {
            code: "too_many_connections",
            message:
              "A household holds at most 5 Venmo connections, so nothing was stored. Disconnect"
              + " one that is no longer used to make room.",
          },
        },
      },
    });
    thePage();

    fireEvent.click(
      await within(await theWay("Import Venmo statements")).findByRole("button", { name: "Add" }),
    );

    // A refusal that names no field belongs above the form (`IDN-S05`), and it is the server's own
    // sentence: this page's count was right when it was read and the server's is right now.
    expect(
      await screen.findByText(
        "A household holds at most 5 Venmo connections, so nothing was stored. Disconnect one that"
          + " is no longer used to make room.",
      ),
    ).toBeDefined();
  });

  it("SYN-R55 the address the Venmo tile opens is a route that draws this page", async () => {
    // The tile's own address, from the list the box is drawn from, and the route table the application
    // mounts: the two are one address or this fails.
    expect(VENMO.page).toBe(THE_PAGE);

    theApi({ "GET /connections": { body: { connections: [] } } });
    mount([{ path: "/settings", children: [connectionsRoutes] }], { at: THE_PAGE });

    expect(await screen.findByRole("heading", { name: "Add Venmo" })).toBeDefined();
  });
});

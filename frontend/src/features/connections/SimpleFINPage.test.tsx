/**
 * The SimpleFIN page: the claim of a connection, on the service's own page.
 *
 * `docs/mocks/phase-21-connections/add-simplefin.html` is the approved drawing of this page and
 * `docs/amendments/003-simplefin-connections-table-and-services.md` section 5 gives its address. What
 * is proved here is what only this page can be held to: that the four steps stand in the drawing's
 * words, ending where the member goes next; that the form sends the pasted token and the typed name in
 * one claim (`SYN-R02`, `SYN-R04`) and leaves the name out when none was typed (`SYN-R07`); that a
 * refusal naming the token is drawn under the field it is about (`SYN-R04`, `IDN-S05`); that a claim
 * that succeeds lands on the new connection's Edit page (`SYN-R08`); that a Member meets the refused
 * read rather than a form (`SYN-R01`); and that a service holding its own number of connections says so
 * and offers no form at all (`SYN-S54`, `SYN-R06`).
 *
 * **The address is the one the service's tile opens**, read from `services.ts`'s own entry and asserted
 * against the route table: a tile that pointed somewhere this page is not drawn cannot pass, and the
 * two cannot drift apart. `ConnectionsScreen.test.tsx` holds the other half of `SYN-S54` — the tile
 * that reads *4 of 5 in use* and carries that address.
 */
import { fireEvent, screen, waitFor } from "@testing-library/react";

import type { ConnectionFacts, ConnectionState } from "../../lib/api/connections";
import { callsTo, stubApi } from "../../test/apiFake";
import { mount, mountScreen } from "../../test/mount";
import { CONNECTIONS_PATH, connectionsRoutes } from "./routes";
import { SERVICES } from "./services";
import { SimpleFINPage } from "./SimpleFINPage";

const SAM = {
  id: "m-1",
  login_name: "sam",
  display_name: "Sam Rivera",
  role: "OWNER",
  status: "ACTIVE",
  created_at: "2026-11-03T12:00:00+00:00",
};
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

/** `SYN-R55`: the service's own page, which is the address its tile opens (the amendment's section 5). */
const THE_PAGE = "/settings/connections/new/simplefin";

/** One connection, as the list answers with it (`SYN-R07`, `SYN-R53`, `SYN-R58`). */
function connection(facts: {
  id: string;
  name: string;
  state: ConnectionState;
}): ConnectionFacts {
  return {
    id: facts.id,
    name: facts.name,
    service: "SIMPLEFIN",
    // `SYN-R58`: every SimpleFIN connection reads by sync.
    way: "SYNC",
    state: facts.state,
    state_text: "Everything is working. Spendle checks the bank once a day.",
    created_by_member_id: SAM.id,
    created_at: "2026-11-03T12:00:00+00:00",
    last_successful_sync_at: "2026-11-29T06:14:00+00:00",
    last_attempt_at: "2026-11-29T06:14:00+00:00",
    last_attempt_outcome: "SUCCEEDED",
  };
}

/** Four live connections, which is what the drawing's own example data shows (`SYN-R06`). */
const FOUR = [
  connection({ id: "c-1", name: "Northfield Bank", state: "ACTIVE" }),
  connection({ id: "c-2", name: "Lakeside Bank", state: "PAYMENT_DUE" }),
  connection({ id: "c-3", name: "Coastal Credit Union", state: "NEEDS_ATTENTION" }),
  connection({ id: "c-4", name: "Summit Card Services", state: "NEEDS_REATTACH" }),
];

/** The same four and one more, which is the service's whole number of five (`SYN-R06`). */
const FIVE = [...FOUR, connection({ id: "c-5", name: "Old Town Bank", state: "ACTIVE" })];

/** The token the drawing's example data pastes, and the name it types beside it. */
const A_TOKEN =
  "aHR0cHM6Ly9icmlkZ2Uuc2ltcGxlZmluLm9yZy9zaW1wbGVmaW4vY2xhaW0vRVhBTVBMRQ==";

/** The connection a claim made, which is what the claim answers with (`SYN-R07`, `SYN-R08`). */
const MADE = connection({ id: "c-9", name: "Northfield Bank", state: "ACTIVE" });

function theApi(routes: Parameters<typeof stubApi>[0] = {}): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /me": { body: VIEWER },
    // `SYN-R06`: the page counts this service's own live connections, which is the read the box makes.
    "GET /connections": { body: { connections: FOUR } },
    ...routes,
  });
}

/** The page at its own address, with the router's own parameters (`SYN-R55`). */
function thePage(): ReturnType<typeof mountScreen> {
  return mountScreen(<SimpleFINPage />, { at: THE_PAGE, route: THE_PAGE });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the SimpleFIN page", () => {
  it("SYN-R55 SYN-R02 SYN-R04 SYN-R08 draws the four steps and sends the token and the name in one claim", async () => {
    const api = theApi();
    thePage();

    // The page's own words, and the four steps the drawing names: what the member does, and where they
    // go next (`SYN-R55`, `SYN-R15`).
    expect(await screen.findByRole("heading", { name: "Add SimpleFIN Bridge" })).toBeDefined();
    expect(
      screen.getByText(
        "SimpleFIN Bridge reads your bank and card accounts. Spendle can read them and never moves money.",
      ),
    ).toBeDefined();
    for (const step of [
      "Get a setup token",
      "Paste the token",
      "Check the connection",
      "Choose accounts",
    ]) {
      expect(screen.getByRole("heading", { name: step })).toBeDefined();
    }
    expect(
      screen.getByText("Spendle makes one call to the bridge to prove that the token works."),
    ).toBeDefined();
    // The way out of the form is the list the page was opened from.
    expect(screen.getByRole("link", { name: "Cancel" }).getAttribute("href")).toBe(CONNECTIONS_PATH);

    fireEvent.change(screen.getByLabelText("Name"), { target: { value: "Northfield Bank" } });
    fireEvent.change(screen.getByLabelText("Setup token"), { target: { value: A_TOKEN } });
    fireEvent.click(screen.getByRole("button", { name: "Connect" }));

    // `SYN-R02`, `SYN-R04`: one claim, carrying the paste and the name the member typed and nothing else.
    await waitFor(() => {
      expect(callsTo(api.calls, "/connections/claim").length).toBe(1);
    });
    expect(callsTo(api.calls, "/connections/claim")[0]?.body).toEqual({
      setup_token: A_TOKEN,
      name: "Northfield Bank",
    });
  });

  it("SYN-R55 SYN-R07 leaves the name out when the member types none, and says what names it then", async () => {
    const api = theApi();
    thePage();

    // The form stands once the read that counts the service's connections has answered, and the
    // drawing's own hint is what names a connection when no name was typed — which is the server's own
    // rule (`SYN-R07`): a name a member typed wins, and the address the token named is the fallback.
    const tokenField = await screen.findByLabelText("Setup token");
    expect(
      screen.getByText("Optional. If you leave it empty, Spendle uses the name of the bridge."),
    ).toBeDefined();

    fireEvent.change(tokenField, { target: { value: A_TOKEN } });
    fireEvent.click(screen.getByRole("button", { name: "Connect" }));

    await waitFor(() => {
      expect(callsTo(api.calls, "/connections/claim").length).toBe(1);
    });
    // An empty name is left out rather than sent as an empty string, so the server names the connection.
    expect(callsTo(api.calls, "/connections/claim")[0]?.body).toEqual({ setup_token: A_TOKEN });
  });

  it("SYN-R55 SYN-R04 IDN-S05 draws a refusal that names the token under the field it is about", async () => {
    theApi({
      "POST /connections/claim": {
        status: 422,
        body: {
          error: {
            code: "invalid_claim_address",
            message: "A setup token names an address, and 'bridge.example' isn't https.",
            field: "setup_token",
          },
        },
      },
    });
    thePage();

    fireEvent.change(await screen.findByLabelText("Setup token"), {
      target: { value: "not-a-token" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Connect" }));

    // The API's own sentence, under the field it is about, and the form still standing so the paste can
    // be corrected.
    expect(
      await screen.findByText("A setup token names an address, and 'bridge.example' isn't https."),
    ).toBeDefined();
    expect(screen.getByLabelText("Setup token")).toBeDefined();
    expect(screen.getByRole("button", { name: "Connect" })).toBeDefined();
  });

  it("SYN-R55 SYN-R06 shows the server's own refusal when the service fills up behind the form", async () => {
    theApi({
      "POST /connections/claim": {
        status: 409,
        body: {
          error: {
            code: "too_many_connections",
            message:
              "A household holds at most 5 SimpleFIN connections, so nothing was stored. Disconnect"
              + " one that is no longer used to make room.",
          },
        },
      },
    });
    thePage();

    fireEvent.change(await screen.findByLabelText("Setup token"), { target: { value: A_TOKEN } });
    fireEvent.click(screen.getByRole("button", { name: "Connect" }));

    // A refusal that names no field belongs above the form rather than under a box (`IDN-S05`), and it
    // is the server's own sentence: this page's count was right when it was read and the server's is
    // right now, and the server is the one that decides (`SYN-R06`).
    expect(
      await screen.findByText(
        "A household holds at most 5 SimpleFIN connections, so nothing was stored. Disconnect one that"
        + " is no longer used to make room.",
      ),
    ).toBeDefined();
  });

  it("SYN-R55 SYN-R08 lands a successful claim on the new connection's Edit page", async () => {
    theApi({
      "POST /connections/claim": {
        body: { claim: { claim_address: "bridge.simplefin.org", connection: MADE } },
      },
    });
    // The address a claim lands on, drawn by its own route: the amendment's decision 5 puts the member
    // where they choose the connection's accounts (`SYN-R15`).
    mount(
      [
        { path: THE_PAGE, element: <SimpleFINPage /> },
        {
          path: "/settings/connections/:connectionId/edit",
          element: <p>the connection&apos;s Edit page</p>,
        },
        { path: "*", element: <span /> },
      ],
      { at: THE_PAGE },
    );

    fireEvent.change(await screen.findByLabelText("Setup token"), { target: { value: A_TOKEN } });
    fireEvent.click(screen.getByRole("button", { name: "Connect" }));

    expect(await screen.findByText("the connection's Edit page")).toBeDefined();
  });

  it("SYN-S54 SYN-R55 SYN-R06 says all 5 are in use and offers no form when the service is full", async () => {
    theApi({ "GET /connections": { body: { connections: FIVE } } });
    thePage();

    // `SYN-R06`: the count is this service's own live connections against its own number, and the page
    // says so and what to do about it.
    expect(await screen.findByText("All 5 SimpleFIN connections are in use")).toBeDefined();
    expect(
      screen.getByText("Disconnect a connection that you do not use. Then you can add a new one."),
    ).toBeDefined();
    expect(screen.getByText("5 of 5 in use")).toBeDefined();
    // `SYN-R55`: the page offers no form at all.
    expect(screen.queryByLabelText("Setup token")).toBeNull();
    expect(screen.queryByLabelText("Name")).toBeNull();
    expect(screen.queryByRole("button", { name: "Connect" })).toBeNull();
  });

  it("SYN-R55 SYN-R06 counts the service's live connections and shows the form when there is room", async () => {
    theApi();
    thePage();

    // The drawing's own example: four of five in use, and the form to make the fifth.
    expect(await screen.findByText("4 of 5 in use")).toBeDefined();
    expect(screen.getByText("Syncs daily at")).toBeDefined();
    expect(screen.getByText("06:00")).toBeDefined();
    expect(screen.getByLabelText("Setup token")).toBeDefined();
  });

  it("SYN-R55 SYN-R01 shows a Member the refused read rather than a form", async () => {
    theApi({
      "GET /connections": {
        status: 403,
        body: { error: { code: "forbidden", message: "Only an Owner can manage connections." } },
      },
    });
    thePage();

    // Section 2's one shape for a failed read, and no form: a page that could not count the service's
    // connections cannot promise there is room for one more.
    expect(await screen.findByText("Couldn't load connections.")).toBeDefined();
    expect(screen.queryByLabelText("Setup token")).toBeNull();
  });

  it("SYN-R55 the address the service's tile opens is a route that draws this page", async () => {
    // The tile's own address, from the list the box is drawn from, and the route table the application
    // mounts: the two are one address or this fails.
    expect(SERVICES.find((one) => one.code === "SIMPLEFIN")?.page).toBe(THE_PAGE);

    theApi({ "GET /connections": { body: { connections: [] } } });
    mount([{ path: "/settings", children: [connectionsRoutes] }], { at: THE_PAGE });

    expect(await screen.findByRole("heading", { name: "Add SimpleFIN Bridge" })).toBeDefined();
  });
});

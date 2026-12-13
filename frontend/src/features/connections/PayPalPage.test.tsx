/**
 * The PayPal page: the two ways a PayPal connection is made, side by side.
 *
 * `docs/mocks/phase-23-paypal/add-paypal.html` is the approved drawing, and its decisions are what this
 * file is held to: the two ways stand side by side, each with its own form, because the way is chosen
 * once and never changes (`PPL-R01`) — a name, a client ID and a secret, and **Connect** for the way by
 * sync (`PPL-R02`), and a name and **Add** for the way by file, which makes no request to PayPal at all
 * (`PPL-R04`); a refusal that names a field is drawn under it (`IDN-S05`); either way lands on the new
 * connection's Edit page, where its account is chosen; and a service holding its number of connections
 * says so and offers no form (`SYN-R55`, `SYN-R06`).
 *
 * What only this page can be held to is the one call each of its forms sends, the fields it sends, and
 * where it goes when the call lands: whether PayPal accepts a credential, whether a sixth connection is
 * refused, and whether a connection by file reports one account are the fake's and the server's
 * (`PPL-S01`, `S02`, `S03`, `S05`). A refusal's words are the API's own, printed as they arrive.
 *
 * `SYN-S58`'s page half — the two tiles, and the third act of each row — is `ConnectionsScreen.test.tsx`'s.
 * What is here is the address the PayPal tile opens, asserted against the route table, so a tile and a
 * page cannot drift apart.
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import type { ConnectionFacts, ConnectionState, ConnectionWay } from "../../lib/api/connections";
import { callsTo, stubApi } from "../../test/apiFake";
import { mount, mountScreen } from "../../test/mount";
import { PayPalPage } from "./PayPalPage";
import { connectionsRoutes } from "./routes";
import { PAYPAL } from "./services";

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
const THE_PAGE = "/settings/connections/new/paypal";

/** One PayPal connection, as the list answers with it (`SYN-R07`, `SYN-R53`, `SYN-R58`). */
function connection(facts: {
  id: string;
  name: string;
  way: ConnectionWay;
  state?: ConnectionState;
  owner?: string;
}): ConnectionFacts {
  return {
    id: facts.id,
    name: facts.name,
    service: "PAYPAL",
    way: facts.way,
    state: facts.state ?? "ACTIVE",
    state_text: "Everything is working. Spendle checks PayPal once a day.",
    created_by_member_id: facts.owner ?? SAM.id,
    created_at: "2026-11-03T12:00:00+00:00",
    last_successful_sync_at: "2026-11-29T06:16:00+00:00",
    last_attempt_at: "2026-11-29T06:16:00+00:00",
    last_attempt_outcome: "SUCCEEDED",
  };
}

/** The drawing's own example: one PayPal connection by sync and one by file, of PayPal's five. */
const TWO = [
  connection({ id: "c-1", name: "Shop PayPal", way: "SYNC" }),
  connection({ id: "c-2", name: "Alex's PayPal", way: "FILE", owner: ALEX.id }),
];

/**
 * `PPL-S03`'s household: three PayPal connections by sync and two by file, which is PayPal's whole
 * number of five — counted over both ways, because the number is the service's (`SYN-R06`, `PPL-R01`).
 */
const FIVE = [
  connection({ id: "c-1", name: "Shop PayPal", way: "SYNC" }),
  connection({ id: "c-2", name: "Work PayPal", way: "SYNC" }),
  connection({ id: "c-3", name: "Sam's PayPal", way: "SYNC" }),
  connection({ id: "c-4", name: "Alex's PayPal", way: "FILE", owner: ALEX.id }),
  connection({ id: "c-5", name: "Old PayPal file", way: "FILE" }),
];

/** The two values the drawing's example data pastes, and the name it types beside them. */
const A_CLIENT_ID = "AYx7kN2qD8vLmP0rT5wZ3bE9hJ6cF1sG4uR8nV2yK0aQ";
const A_SECRET = "EXAMPLE-SECRET-VALUE-0000";

/** The connection a form made, which is what each way answers with (`PPL-R02`, `PPL-R04`). */
const MADE = connection({ id: "c-9", name: "Shop PayPal", way: "SYNC" });

function theApi(routes: Parameters<typeof stubApi>[0] = {}): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /me": { body: VIEWER },
    // `SYN-R06`: the page counts PayPal's own live connections of both ways, against its own number.
    "GET /connections": { body: { connections: TWO } },
    ...routes,
  });
}

/** The page at its own address, with the router's own parameters (`SYN-R55`). */
function thePage(): ReturnType<typeof mountScreen> {
  return mountScreen(<PayPalPage />, { at: THE_PAGE, route: THE_PAGE });
}

/** One way's panel, found by its own title — the drawing labels each one (`PPL-R01`). */
async function theWay(title: string): Promise<HTMLElement> {
  // The ways stand once the read that counts PayPal's connections has answered, so a test waits for one
  // rather than reading the page's loading shapes.
  return await screen.findByRole("region", { name: title });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the PayPal page", () => {
  it("PPL-R01 SYN-R55 draws the two ways side by side, each with its own form and its own steps", async () => {
    theApi();
    thePage();

    // The page's own words, and the two ways of `PPL-R01`: the way is chosen once, so both stand here.
    expect(await screen.findByRole("heading", { name: "Add PayPal" })).toBeDefined();
    expect(
      screen.getByText(
        "Spendle reads your PayPal activity in one of two ways. Spendle can read it and never moves money.",
      ),
    ).toBeDefined();

    const bySync = await theWay("Sync with PayPal");
    expect(
      within(bySync).getByText(
        "For a PayPal Business account. Spendle reads your activity once a day.",
      ),
    ).toBeDefined();
    for (const step of [
      "Make an app",
      "Turn on Transaction search",
      "Copy the client ID and the secret",
    ]) {
      expect(within(bySync).getByRole("heading", { name: step })).toBeDefined();
    }

    const byFile = await theWay("Import activity files");
    expect(
      within(byFile).getByText(
        "For any PayPal account. You download a file from PayPal, and Spendle reads it.",
      ),
    ).toBeDefined();
    for (const step of ["Add the connection", "Choose the account", "Import a file"]) {
      expect(within(byFile).getByRole("heading", { name: step })).toBeDefined();
    }

    // `SYN-R06`: the side panel counts PayPal's own live connections against its own number, and the
    // household's own sync hour stands beside the figure.
    expect(screen.getByText("2 of 5 in use")).toBeDefined();
    expect(screen.getByText("Syncs daily at")).toBeDefined();
    expect(screen.getByText("06:00")).toBeDefined();
    // The way out of either form is the list the page was opened from.
    for (const cancel of screen.getAllByRole("link", { name: "Cancel" })) {
      expect(cancel.getAttribute("href")).toBe("/settings/connections");
    }
  });

  it("PPL-S01 PPL-R02 sends the client ID, the secret and the name in one call, and lands on Edit", async () => {
    const api = theApi({
      "POST /connections/paypal/sync": { body: { connection: MADE } },
    });
    mount(
      [
        { path: THE_PAGE, element: <PayPalPage /> },
        {
          path: "/settings/connections/:connectionId/edit",
          element: <p>the connection&apos;s Edit page</p>,
        },
        { path: "*", element: <span /> },
      ],
      { at: THE_PAGE },
    );

    const bySync = await theWay("Sync with PayPal");
    fireEvent.change(await within(bySync).findByLabelText("Name"), {
      target: { value: "Shop PayPal" },
    });
    fireEvent.change(within(bySync).getByLabelText("Client ID"), {
      target: { value: A_CLIENT_ID },
    });
    fireEvent.change(within(bySync).getByLabelText("Secret"), { target: { value: A_SECRET } });
    fireEvent.click(within(bySync).getByRole("button", { name: "Connect" }));

    // `PPL-R02`: one call, carrying the two values and the name the member typed and nothing else.
    await waitFor(() => {
      expect(callsTo(api.calls, "/connections/paypal/sync").length).toBe(1);
    });
    expect(callsTo(api.calls, "/connections/paypal/sync")[0]?.body).toEqual({
      client_id: A_CLIENT_ID,
      secret: A_SECRET,
      name: "Shop PayPal",
    });
    // `SYN-R55`: a claim that succeeds lands on the new connection's Edit page, where its account is
    // chosen (`SYN-R15`).
    expect(await screen.findByText("the connection's Edit page")).toBeDefined();
  });

  it("PPL-S02 IDN-S05 draws PayPal's refusal under the fields, and the form stands", async () => {
    theApi({
      "POST /connections/paypal/sync": {
        status: 422,
        body: {
          error: {
            code: "paypal_credential_refused",
            message:
              "PayPal did not accept this client ID and secret. Copy both again from the live app.",
            field: "secret",
          },
        },
      },
    });
    thePage();

    const bySync = await theWay("Sync with PayPal");
    fireEvent.change(await within(bySync).findByLabelText("Client ID"), {
      target: { value: A_CLIENT_ID },
    });
    fireEvent.change(within(bySync).getByLabelText("Secret"), { target: { value: A_SECRET } });
    fireEvent.click(within(bySync).getByRole("button", { name: "Connect" }));

    // The API's own sentence, under the fields it is about (`PPL-R02`), and the form still standing so
    // the paste can be corrected.
    expect(
      await screen.findByText(
        "PayPal did not accept this client ID and secret. Copy both again from the live app.",
      ),
    ).toBeDefined();
    expect(within(bySync).getByLabelText("Client ID")).toBeDefined();
    expect(within(bySync).getByRole("button", { name: "Connect" })).toBeDefined();
  });

  it("PPL-S05 PPL-R04 makes a connection by file from a name alone, and offers it no credential", async () => {
    const api = theApi({
      "POST /connections/paypal/file": { body: { connection: MADE } },
    });
    mount(
      [
        { path: THE_PAGE, element: <PayPalPage /> },
        {
          path: "/settings/connections/:connectionId/edit",
          element: <p>the connection&apos;s Edit page</p>,
        },
        { path: "*", element: <span /> },
      ],
      { at: THE_PAGE },
    );

    const byFile = await theWay("Import activity files");
    // `PPL-R04`: this way asks for a name alone. It makes no request to PayPal, so it has no credential
    // to ask for (`PPL-R05`), and it is the way any PayPal account may be read by.
    expect(within(byFile).queryByLabelText("Client ID")).toBeNull();
    expect(within(byFile).queryByLabelText("Secret")).toBeNull();

    fireEvent.change(await within(byFile).findByLabelText("Name"), {
      target: { value: "Alex's PayPal" },
    });
    fireEvent.click(within(byFile).getByRole("button", { name: "Add" }));

    await waitFor(() => {
      expect(callsTo(api.calls, "/connections/paypal/file").length).toBe(1);
    });
    expect(callsTo(api.calls, "/connections/paypal/file")[0]?.body).toEqual({
      name: "Alex's PayPal",
    });
    // No credential was sent, and nothing was asked of PayPal: this way's only act is the connection.
    expect(callsTo(api.calls, "/connections/paypal/sync").length).toBe(0);
    expect(await screen.findByText("the connection's Edit page")).toBeDefined();
  });

  it("PPL-R04 SYN-R07 leaves the name out when the member types none, and says what names it then", async () => {
    const api = theApi({ "POST /connections/paypal/file": { body: { connection: MADE } } });
    thePage();

    const byFile = await theWay("Import activity files");
    // `PPL-R02`, `PPL-R04`: the field is optional, and the drawing says what Spendle uses instead.
    expect(
      within(byFile).getByText("Optional. If you leave it empty, Spendle uses the name PayPal."),
    ).toBeDefined();

    fireEvent.click(await within(byFile).findByRole("button", { name: "Add" }));

    await waitFor(() => {
      expect(callsTo(api.calls, "/connections/paypal/file").length).toBe(1);
    });
    // An empty name is left out rather than sent as an empty string, so the server names the connection.
    expect(callsTo(api.calls, "/connections/paypal/file")[0]?.body).toEqual({});
  });

  it("PPL-S03 SYN-R06 counts both ways against PayPal's five, and says so when all five are in use", async () => {
    theApi({ "GET /connections": { body: { connections: FIVE } } });
    thePage();

    // `SYN-R06`, `PPL-R01`: the number is counted over a service's connections of *both* ways, so three
    // by sync and two by file fill PayPal's five.
    expect(await screen.findByText("All 5 PayPal connections are in use")).toBeDefined();
    expect(
      screen.getByText("Disconnect a connection that you do not use. Then you can add a new one."),
    ).toBeDefined();
    expect(screen.getByText("5 of 5 in use")).toBeDefined();
    // `SYN-R55`: the page offers no form at all — neither way's.
    expect(screen.queryByLabelText("Client ID")).toBeNull();
    expect(screen.queryByLabelText("Secret")).toBeNull();
    expect(screen.queryByRole("button", { name: "Connect" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Add" })).toBeNull();
  });

  it("SYN-R55 SYN-R06 shows the server's own refusal when PayPal fills up behind the form", async () => {
    theApi({
      "POST /connections/paypal/file": {
        status: 409,
        body: {
          error: {
            code: "too_many_connections",
            message:
              "A household holds at most 5 PayPal connections, so nothing was stored. Disconnect"
              + " one that is no longer used to make room.",
          },
        },
      },
    });
    thePage();

    fireEvent.click(
      await within(await theWay("Import activity files")).findByRole("button", { name: "Add" }),
    );

    // A refusal that names no field belongs above the forms rather than under a box (`IDN-S05`), and it
    // is the server's own sentence: this page's count was right when it was read and the server's is
    // right now, and the server is the one that decides (`SYN-R06`).
    expect(
      await screen.findByText(
        "A household holds at most 5 PayPal connections, so nothing was stored. Disconnect one that"
        + " is no longer used to make room.",
      ),
    ).toBeDefined();
  });

  it("SYN-R55 SYN-R01 shows a Member the refused read rather than a form", async () => {
    theApi({
      "GET /connections": {
        status: 403,
        body: { error: { code: "forbidden", message: "Only an Owner can manage connections." } },
      },
    });
    thePage();

    // Section 2's one shape for a failed read, and no form: a page that could not count PayPal's
    // connections cannot promise there is room for one more.
    expect(await screen.findByText("Couldn't load connections.")).toBeDefined();
    expect(screen.queryByLabelText("Client ID")).toBeNull();
    expect(screen.queryByRole("button", { name: "Add" })).toBeNull();
  });

  it("SYN-R55 the address the PayPal tile opens is a route that draws this page", async () => {
    // The tile's own address, from the list the box is drawn from, and the route table the application
    // mounts: the two are one address or this fails.
    expect(PAYPAL.page).toBe(THE_PAGE);

    theApi({ "GET /connections": { body: { connections: [] } } });
    mount([{ path: "/settings", children: [connectionsRoutes] }], { at: THE_PAGE });

    expect(await screen.findByRole("heading", { name: "Add PayPal" })).toBeDefined();
  });
});

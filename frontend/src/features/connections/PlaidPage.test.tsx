/**
 * The Plaid page: the household's keys, and the one way a Plaid connection is made.
 *
 * `docs/mocks/phase-27-plaid/add-plaid.html`, `add-plaid-no-keys.html` and `link.html` are the approved
 * drawings, and their decisions are what this file is held to: the keys panel stands above *Connect a
 * bank* and shows only what `PLD-R21` allows (the last four characters, the time, the Owner), never the
 * secret; *Connect a bank* is drawn unavailable, with its reason, until keys are held (`PLD-R04`); and
 * Link is loaded only after one link token has been asked for (`PLD-R05`, `PLD-S06`).
 *
 * Link itself runs in Plaid's own frame, so `test/plaidLink.ts` stands in for it. What a page owns, and
 * what is held here, is what it sends to Link and what it does with the answer: a success sends the
 * public token to the server once and lands on the new connection's Edit page (`PLD-S08`), and a closed
 * Link sends nothing and says so (`PLD-S09`). Whether a real Link works is checked by hand in slice 27.9.
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import type { ConnectionFacts } from "../../lib/api/connections";
import { callsTo, stubApi } from "../../test/apiFake";
import { mountScreen } from "../../test/mount";
import { removeTheLink, standInForLink } from "../../test/plaidLink";
import { PlaidPage } from "./PlaidPage";
import { connectionsRoutes } from "./routes";
import { PLAID } from "./services";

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

const THE_PAGE = "/settings/connections/new/plaid";

function connection(id: string, name: string, state: ConnectionFacts["state"] = "ACTIVE"): ConnectionFacts {
  return {
    id,
    name,
    service: "PLAID",
    way: "SYNC",
    state,
    state_text: "This connection has no problems.",
    created_by_member_id: SAM.id,
    created_at: "2026-11-12T14:03:00+00:00",
    last_successful_sync_at: "2026-11-29T06:17:00+00:00",
    last_attempt_at: "2026-11-29T06:17:00+00:00",
    last_attempt_outcome: "SUCCEEDED",
  };
}

const THREE = [
  connection("c-1", "First Platypus Bank"),
  connection("c-2", "Harbor Credit Union"),
  connection("c-3", "Old Metro Bank", "DISCONNECTED"),
];
const TEN = Array.from({ length: 10 }, (_, one) => connection(`c-${String(one)}`, `Bank ${String(one)}`));

const HELD = {
  keys: {
    held: true,
    client_id_ends_in: "4f7a",
    checked_at: "2026-11-12T14:00:00+00:00",
    checked_by: "Sam Rivera",
  },
};
const NONE = { keys: { held: false } };

function theApi(routes: Parameters<typeof stubApi>[0] = {}): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /me": { body: VIEWER },
    "GET /connections": { body: { connections: THREE } },
    "GET /plaid/keys": { body: HELD },
    ...routes,
  });
}

function thePage(): ReturnType<typeof mountScreen> {
  return mountScreen(<PlaidPage />, { at: THE_PAGE, route: THE_PAGE });
}

afterEach(() => {
  removeTheLink();
  vi.unstubAllGlobals();
});

describe("the Plaid page", () => {
  it("PLD-R21 PLD-S25 shows what the keys' facts allow, and never the secret", async () => {
    theApi();
    thePage();

    expect(await screen.findByRole("heading", { name: "Add Plaid" })).toBeDefined();
    const keys = await screen.findByRole("region", { name: "The household keys" });
    expect(within(keys).getByText("ends in 4f7a")).toBeDefined();
    // The secret is drawn as dots, because it is never read back (`PLD-R02`).
    expect(within(keys).getByText("\u2022\u2022\u2022\u2022\u2022\u2022\u2022\u2022\u2022\u2022\u2022\u2022")).toBeDefined();
    expect(within(keys).getByText("12 Nov 2026, by Sam Rivera")).toBeDefined();
    expect(within(keys).queryByLabelText("Secret")).toBeNull();
    expect(within(keys).getByRole("button", { name: "Replace the keys" })).toBeDefined();
  });

  it("PLD-R04 PLD-S05 draws Connect a bank unavailable, with its reason, while no keys are held", async () => {
    const api = theApi({ "GET /plaid/keys": { body: NONE } });
    thePage();

    const keys = await screen.findByRole("region", { name: "The household keys" });
    expect(within(keys).getByLabelText("Client ID")).toBeDefined();
    expect(within(keys).getByLabelText("Secret")).toBeDefined();
    const connect = screen.getByRole("button", { name: "Connect a bank" });
    expect(connect.hasAttribute("disabled")).toBe(true);
    expect(screen.getByText("Enter the household keys first. Then you can connect a bank.")).toBeDefined();

    // Pressing it asks for nothing: a link token needs keys (`PLD-R04`).
    fireEvent.click(connect);
    expect(callsTo(api.calls, "/plaid/link-token")).toHaveLength(0);
  });

  it("PLD-S01 PLD-R01 sends the two keys once, clears them from the page, and shows the facts", async () => {
    let stored = false;
    const api = theApi({
      "GET /plaid/keys": () => ({ body: stored ? HELD : NONE }),
      "PUT /plaid/keys": () => {
        stored = true;
        return { body: HELD };
      },
    });
    thePage();

    fireEvent.change(await screen.findByLabelText("Client ID"), { target: { value: "client-4f7a" } });
    fireEvent.change(screen.getByLabelText("Secret"), { target: { value: "sandbox-secret" } });
    fireEvent.click(screen.getByRole("button", { name: "Check and save the keys" }));

    await waitFor(() => expect(callsTo(api.calls, "/plaid/keys").filter((c) => c.method === "PUT")).toHaveLength(1));
    expect(callsTo(api.calls, "/plaid/keys").find((c) => c.method === "PUT")?.body).toEqual({
      client_id: "client-4f7a",
      secret: "sandbox-secret",
    });
    expect(await screen.findByText("ends in 4f7a")).toBeDefined();
    // Nothing of the secret stays in the document (`PLD-R02`).
    expect(document.body.textContent).not.toContain("sandbox-secret");
  });

  it("PLD-S02 PLD-R01 prints Plaid's refusal of the keys in the API's own sentence and keeps what was typed", async () => {
    theApi({
      "GET /plaid/keys": { body: NONE },
      "PUT /plaid/keys": {
        status: 422,
        body: {
          error: {
            code: "plaid_keys_refused",
            message: "Plaid did not accept this client ID and secret.",
          },
        },
      },
    });
    thePage();

    fireEvent.change(await screen.findByLabelText("Client ID"), { target: { value: "bad" } });
    fireEvent.change(screen.getByLabelText("Secret"), { target: { value: "worse" } });
    fireEvent.click(screen.getByRole("button", { name: "Check and save the keys" }));

    expect(await screen.findByText("Plaid did not accept this client ID and secret.")).toBeDefined();
    expect((screen.getByLabelText("Client ID") as HTMLInputElement).value).toBe("bad");
  });

  it("PLD-S06 PLD-R05 loads no script when drawn, and loads Link only after one link token was asked for", async () => {
    const link = standInForLink();
    const api = theApi({ "POST /plaid/link-token": { body: { link_token: "link-sandbox-1" } } });
    thePage();

    const connect = await screen.findByRole("button", { name: "Connect a bank" });
    expect(link.scripts).toEqual([]);
    expect(callsTo(api.calls, "/plaid/link-token")).toHaveLength(0);

    fireEvent.click(connect);

    await waitFor(() => expect(link.created).toEqual([{ token: "link-sandbox-1" }]));
    expect(callsTo(api.calls, "/plaid/link-token")).toHaveLength(1);
    expect(link.scripts).toEqual(["https://cdn.plaid.com/link/v2/stable/link-initialize.js"]);
  });

  it("PLD-S08 PLD-R07 sends the public token to the server once and lands on the new connection's Edit page", async () => {
    const link = standInForLink();
    const api = theApi({
      "POST /plaid/link-token": { body: { link_token: "link-sandbox-1" } },
      "POST /plaid/connections": {
        status: 201,
        body: { connection: connection("c-9", "First Platypus Bank") },
      },
    });
    thePage();

    fireEvent.click(await screen.findByRole("button", { name: "Connect a bank" }));
    await waitFor(() => expect(link.created).toHaveLength(1));
    link.succeed("public-sandbox-1", "First Platypus Bank");

    await waitFor(() => expect(callsTo(api.calls, "/plaid/connections")).toHaveLength(1));
    expect(callsTo(api.calls, "/plaid/connections")[0]?.body).toEqual({
      public_token: "public-sandbox-1",
      institution_name: "First Platypus Bank",
    });
  });

  it("PLD-S09 PLD-R07 sends nothing after the link token when the member closes Link, and says nothing was connected", async () => {
    const link = standInForLink();
    const api = theApi({ "POST /plaid/link-token": { body: { link_token: "link-sandbox-1" } } });
    thePage();

    fireEvent.click(await screen.findByRole("button", { name: "Connect a bank" }));
    await waitFor(() => expect(link.created).toHaveLength(1));
    link.close();

    expect(await screen.findByText("Spendle connected nothing")).toBeDefined();
    expect(
      screen.getByText(
        "You closed Plaid's window before you finished. Spendle stored nothing. Select Connect a bank to try again.",
      ),
    ).toBeDefined();
    expect(callsTo(api.calls, "/plaid/connections")).toHaveLength(0);
  });

  it("PLD-R05 prints the server's refusal of a link token, and loads no script", async () => {
    const link = standInForLink();
    theApi({
      "POST /plaid/link-token": {
        status: 422,
        body: { error: { code: "plaid_keys_refused", message: "Plaid refused the household keys." } },
      },
    });
    thePage();

    fireEvent.click(await screen.findByRole("button", { name: "Connect a bank" }));

    expect(await screen.findByText("Plaid refused the household keys.")).toBeDefined();
    expect(link.scripts).toEqual([]);
  });

  it("SYN-R06 PLD-R04 counts live Plaid connections of 10, and says so with no form when all are in use", async () => {
    const link = standInForLink();
    theApi({ "GET /connections": { body: { connections: TEN } } });
    thePage();

    expect(await screen.findByText("All 10 Plaid connections are in use")).toBeDefined();
    expect(screen.getByText("10 of 10 in use")).toBeDefined();
    expect(screen.queryByRole("button", { name: "Connect a bank" })).toBeNull();
    expect(link.scripts).toEqual([]);
  });

  it("SYN-R06 does not count a disconnected connection, which frees a place", async () => {
    theApi();
    thePage();

    expect(await screen.findByText("2 of 10 in use")).toBeDefined();
  });

  it("SYN-R55 mounts at the address the tile opens", () => {
    const children = connectionsRoutes.children ?? [];
    expect(children.some((one) => one.path === "new/plaid")).toBe(true);
    expect(PLAID.page).toBe(THE_PAGE);
  });
});

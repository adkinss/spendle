/**
 * The address the choice of accounts was read at on its own: `/settings/connections/{id}/map-accounts`.
 *
 * The screen's own cases moved into `ConnectionEditScreen.test.tsx` in slice 21.6, which is what the
 * amendment's section 6 asks: the choice of accounts is one panel of Edit now, and its assertions moved
 * with it unchanged, because the behaviour did not. What is left here is the one claim this address
 * still makes: it answers with the panel, so a bookmark — and `GST-R01` step 2 — reaches the choice of
 * accounts until 21.7 points the address at Edit.
 */
import { screen } from "@testing-library/react";

import { stubApi } from "../../test/apiFake";
import { mountScreen } from "../../test/mount";
import { ReportedAccountsScreen } from "./ReportedAccountsScreen";

const SAM = {
  id: "m-1",
  login_name: "sam",
  display_name: "Sam Rivera",
  role: "OWNER",
  status: "ACTIVE",
  created_at: "2026-11-03T12:00:00+00:00",
};

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the map accounts address", () => {
  it("SYN-R15 SYN-R16 draws the choice of accounts, which is Edit's own panel", async () => {
    stubApi({
      "GET /me": {
        body: {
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
        },
      },
      "GET /members": { body: { members: [SAM] } },
      "GET /accounts": { body: { accounts: [] } },
      "GET /connections": { body: { connections: [{ id: "c-1", name: "Northfield Bank" }] } },
      "GET /connections/c-1/reported-accounts": {
        body: {
          connection_id: "c-1",
          reported_by: "Northfield Bank",
          last_reported_at: "2026-11-29T06:14:00+00:00",
          counts: { reported: 1, mapped: 0, ignored: 0, not_tracked: 1, duplicates: 0 },
          accounts: [
            {
              id: "r-1",
              source_account_id: "1291-8823",
              conn_id: "CON-1",
              name: "Everyday Checking",
              currency: "USD",
              state: "UNMAPPED",
              spendle_account_id: null,
              reported_at: "2026-11-29T06:14:00+00:00",
              no_longer_reported: false,
              duplicate_of_connection_id: null,
            },
          ],
        },
      },
    });
    mountScreen(<ReportedAccountsScreen />, {
      route: "/settings/connections/:connectionId/map-accounts",
      at: "/settings/connections/c-1/map-accounts",
    });

    expect(await screen.findByRole("heading", { name: "Choose accounts" })).toBeDefined();
    // The panel's own read is what draws the rows, so the table is waited for rather than assumed.
    expect(await screen.findByText("Reported accounts")).toBeDefined();
    expect(screen.getByText("Everyday Checking")).toBeDefined();
    expect(screen.getByRole("button", { name: "Add" })).toBeDefined();
  });
});

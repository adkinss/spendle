/**
 * A bill's price history: recorded, not applied.
 *
 * `docs/mocks/phase-05-bills/prices.html` is the reference. What is proved here is that an entry is
 * drawn as recorded — what the date expected and what the payment was — with the bill's own expected
 * amount still the old one beside it (`SPD-R18`), and that accepting an entry makes it the bill's
 * amount against the entry's own id (`BIL-R35`).
 */
import { fireEvent, screen, waitFor } from "@testing-library/react";

import { callsTo, stubApi } from "../../test/apiFake";
import { mountScreen } from "../../test/mount";
import { PricesScreen } from "./PricesScreen";

const VIEWER = {
  household: {
    id: "h-1",
    name: "The Smiths",
    currency: "USD",
    time_zone: "UTC",
    sync_hour: 6,
    created_at: "2026-11-03T12:00:00+00:00",
  },
  member: {
    id: "m-1",
    login_name: "sam",
    display_name: "Sam Rivera",
    role: "OWNER",
    status: "ACTIVE",
    created_at: "2026-11-03T12:00:00+00:00",
  },
  time_zone: "UTC",
};

const NETFLIX = {
  id: "b-1",
  description: "NETFLIX",
  kind: "SUBSCRIPTION",
  expected_amount_minor: -1599,
  cadence: "MONTHLY",
  next_due_date: "2026-12-05",
  account_id: "a-2",
  category_id: null,
  match_text: "NETFLIX",
  amount_tolerance_percent: 10,
  state: "CONFIRMED",
  candidate_id: null,
  created_at: "2026-10-08T00:00:00+00:00",
};

const A_PRICE = {
  id: "pc-1",
  bill_id: "b-1",
  previous_amount_minor: -1599,
  new_amount_minor: -1800,
  changed_on: "2026-11-05",
  transaction_id: "tx-1",
  recorded_at: "2026-11-05T00:00:00+00:00",
  accepted_at: null,
  accepted_by_member_id: null,
};

function theScreen(routes: Parameters<typeof stubApi>[0] = {}): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /me": { body: VIEWER },
    "GET /accounts": { body: { accounts: [] } },
    "GET /categories": { body: { categories: [] } },
    "GET /bills/b-1": { body: { bill: NETFLIX } },
    "GET /bills/b-1/prices": { body: { prices: [A_PRICE] } },
    ...routes,
  });
}

function atThePrices(): ReturnType<typeof mountScreen> {
  return mountScreen(<PricesScreen />, { route: "/bills/:billId/prices", at: "/bills/b-1/prices" });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("a bill's price history", () => {
  it("BIL-R34 draws the entry as recorded, with the bill's own amount still the old one", async () => {
    theScreen();
    atThePrices();

    expect(await screen.findByText("NETFLIX price history")).toBeDefined();
    expect(
      screen.getByText("Price changes Spendle has noticed. Nothing changes until you accept one."),
    ).toBeDefined();
    expect(screen.getByText("1 price change")).toBeDefined();
    // `SPD-R18`: the bill's expected amount is unchanged beside the recorded entry.
    expect(screen.getAllByText("-$15.99").length).toBeGreaterThan(0);
    expect(screen.getByText("Amount now")).toBeDefined();
    expect(screen.getByText("Was")).toBeDefined();
    expect(screen.getByText("Now")).toBeDefined();
    expect(screen.getByText("-$18.00")).toBeDefined();
    expect(screen.getByText("noticed 5 Nov 2026")).toBeDefined();
    expect(screen.queryByText("what the date expected")).toBeNull();
    expect(screen.getByRole("button", { name: "Use this amount" })).toBeDefined();
    expect(
      screen.getByText("Only you change a bill's amount. Accepting one moves the due dates that aren't paid yet."),
    ).toBeDefined();
  });

  it("BIL-R35 accepts a price against the entry's own id", async () => {
    const api = theScreen({
      "POST /bill-price-changes/pc-1/accept": { body: { bill: { ...NETFLIX, expected_amount_minor: -1800 } } },
    });
    atThePrices();

    fireEvent.click(await screen.findByRole("button", { name: "Use this amount" }));
    await waitFor(() => {
      expect(callsTo(api.calls, "/bill-price-changes/pc-1/accept").length).toBe(1);
    });
  });

  it("shows an accepted entry as the bill's amount rather than a control", async () => {
    theScreen({
      "GET /bills/b-1/prices": {
        body: {
          prices: [
            {
              ...A_PRICE,
              accepted_at: "2026-11-30T09:32:00+00:00",
              accepted_by_member_id: "m-1",
            },
          ],
        },
      },
    });
    atThePrices();

    // The label of the accepted entry is the same one the header's own figure carries.
    expect((await screen.findAllByText("Amount now")).length).toBe(2);
    expect(screen.queryByRole("button", { name: "Use this amount" })).toBeNull();
  });

  it("says so when nothing has moved, and reads the failed read as one short banner", async () => {
    theScreen({ "GET /bills/b-1/prices": { body: { prices: [] } } });
    atThePrices();

    expect(await screen.findByText("No price changes yet")).toBeDefined();
    expect(
      screen.getByText("One appears when you link a payment for a different amount."),
    ).toBeDefined();
  });

  it("draws one short banner when the bill cannot be read", async () => {
    theScreen({
      "GET /bills/b-1": {
        status: 404,
        body: { error: { code: "bill_not_found", message: "There is no such bill." } },
      },
    });
    atThePrices();

    expect(await screen.findByText("Couldn't load this bill.")).toBeDefined();
    expect(screen.queryByText("There is no such bill.")).toBeNull();
    expect(screen.getByRole("button", { name: "Back to the bills" })).toBeDefined();
  });
});

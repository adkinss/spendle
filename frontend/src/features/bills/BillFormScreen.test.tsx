/**
 * Add a bill by hand, and change one.
 *
 * `docs/mocks/phase-05-bills/bill-form.html` is the reference. What is proved here is that the same
 * form adds and changes (`BIL-R13`, `BIL-R19`), that a change prefills from the bill's own facts, and
 * that a change sends only the field a member moved — the one fact `BIL-R19` names and `PATCH` reads
 * `model_fields_set` for.
 */
import { fireEvent, screen, waitFor } from "@testing-library/react";

import { callsTo, stubApi } from "../../test/apiFake";
import { mountScreen } from "../../test/mount";
import { BillFormScreen } from "./BillFormScreen";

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

function theScreen(routes: Parameters<typeof stubApi>[0] = {}): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /me": { body: VIEWER },
    "GET /accounts": {
      body: {
        accounts: [
          {
            id: "a-2",
            name: "Rewards Card",
            reported_name: null,
            type: "CREDIT_CARD",
            institution_name: null,
            owner_member_id: "m-1",
            visibility: "SHARED",
            status: "ACTIVE",
            linked: true,
            opening_balance_minor: 0,
            created_at: "2026-11-03T12:00:00+00:00",
            balance: null,
          },
        ],
      },
    },
    "GET /categories": { body: { categories: [] } },
    "GET /bills/b-1": { body: { bill: NETFLIX } },
    ...routes,
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the bill form", () => {
  it("BIL-R13 adds a bill by hand", async () => {
    const api = theScreen({ "POST /bills": { body: { bill: NETFLIX } } });
    mountScreen(<BillFormScreen />, { route: "/bills/new", at: "/bills/new" });

    expect(await screen.findByRole("heading", { name: "Add a bill" })).toBeDefined();
    expect(screen.getByText("Every detail can be changed later.")).toBeDefined();
    expect(screen.getByText("Name it as you'd recognise it")).toBeDefined();
    expect(screen.getByText("Twelve due dates are set from here")).toBeDefined();
    expect(screen.getByText("Optional. No account means the whole household")).toBeDefined();
    expect(screen.getByText("The payment name to match")).toBeDefined();
    expect(screen.getByText("How far off the amount may be")).toBeDefined();

    fireEvent.change(await screen.findByLabelText("Name"), {
      target: { value: "PASSPORT" },
    });
    fireEvent.change(screen.getByLabelText("Amount"), {
      target: { value: "-130.00" },
    });
    fireEvent.change(screen.getByLabelText("First due date"), {
      target: { value: "2027-01-20" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Add bill" }));

    await waitFor(() => {
      const call = callsTo(api.calls, "/bills")[0];
      expect(call).toBeDefined();
      expect((call?.body as Record<string, unknown>)["description"]).toBe("PASSPORT");
      expect((call?.body as Record<string, unknown>)["next_due_date"]).toBe("2027-01-20");
    });
  });

  it("BIL-R19 changes a bill, sending only the field that moved", async () => {
    const api = theScreen({
      "PATCH /bills/b-1": { body: { bill: { ...NETFLIX, expected_amount_minor: -2000 } } },
    });
    mountScreen(<BillFormScreen />, { route: "/bills/:billId/edit", at: "/bills/b-1/edit" });

    // The form prefills from the bill's own facts, and its heading names the bill.
    expect(await screen.findByRole("heading", { name: "Edit NETFLIX" })).toBeDefined();
    expect((screen.getByLabelText("Name") as HTMLInputElement).value).toBe("NETFLIX");
    // `BIL-R21`: what a pause does, in one line beside the form.
    expect(screen.getByText("Paused bills")).toBeDefined();
    expect(
      screen.getByText("A paused bill keeps its dates and its history, and isn't counted in your forecast."),
    ).toBeDefined();
    fireEvent.change(screen.getByLabelText("Amount"), { target: { value: "-20.00" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() => {
      const call = api.calls.find((each) => each.method === "PATCH" && each.path === "/bills/b-1");
      expect(call).toBeDefined();
      expect(call?.body).toEqual({ expected_amount: "-20.00" });
    });
  });
});

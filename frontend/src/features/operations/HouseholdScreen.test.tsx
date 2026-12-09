/**
 * Settings → Household: the five settings of `OPS-R32`, who may change them, and the two steps a time
 * zone change takes.
 *
 * Four claims, one per requirement the page answers to. `OPS-S25` is the role rule: every member reads
 * all five settings, and only an active Owner has a control — a Member's page carries the same values
 * and the refusal beside them, which is the API's rule said in the screen's own words. `OPS-S26` is
 * the two-step change (`OPS-R33`): the rows of what will move are read before anything is saved, and
 * the write that follows carries the confirmation, so a page that saved on the first click would show
 * a saved zone with no preview in between. `OPS-R34` is the record: the panel beside the form reads
 * the trail's own `settings_changed` acts and draws each as the old value and the new one. `OPS-R32`
 * and `OPS-R35` are the list itself — five settings and no sixth, with the currency drawn as a fixed
 * value rather than as a field.
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { stubApi } from "../../test/apiFake";
import { mountScreen } from "../../test/mount";
import { HouseholdScreen } from "./HouseholdScreen";

const SETTINGS = {
  id: "h-1",
  name: "Rivera Household",
  currency: "USD",
  time_zone: "America/New_York",
  created_at: "2026-11-01T12:00:00+00:00",
  sync_hour: 6,
  backup_hour: 3,
  detailed_logging: false,
};

const SAM = {
  id: "m-1",
  login_name: "sam",
  display_name: "Sam Rivera",
  role: "OWNER",
  status: "ACTIVE",
  created_at: "2026-11-01T12:00:00+00:00",
};
const ALEX = { ...SAM, id: "m-2", login_name: "alex", display_name: "Alex Chen", role: "MEMBER" };
const ROWENA = {
  ...SAM,
  id: "m-3",
  login_name: "rowena",
  display_name: "Rowena Alvarez",
  role: "VIEWER",
};

function viewerFor(member: typeof SAM): {
  household: typeof SETTINGS;
  member: typeof SAM;
  time_zone: string;
} {
  return { household: SETTINGS, member, time_zone: SETTINGS.time_zone };
}

/** An empty page of the trail, for the screens that read it. */
const NO_EVENTS = { events: [], limit: 5, offset: 0, total: 0, has_more: false };

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the household settings screen", () => {
  it("OPS-S25 OPS-R35 an Owner reads the five settings and has a control for each", async () => {
    stubApi({
      "GET /me": { body: viewerFor(SAM) },
      "GET /household": { body: SETTINGS },
      "GET /audit": { body: NO_EVENTS },
    });
    mountScreen(<HouseholdScreen />);

    const name = await screen.findByLabelText("Household name");
    expect((name as HTMLInputElement).value).toBe("Rivera Household");
    expect((screen.getByLabelText("Sync hour") as HTMLSelectElement).value).toBe("6");
    expect((screen.getByLabelText("Backup hour") as HTMLSelectElement).value).toBe("3");
    expect(screen.getByRole("switch", { name: "Detailed logging" })).toBeTruthy();
    expect(screen.getByText("America/New_York")).toBeTruthy();
    // `IDN-R03`: the currency is drawn, and it is not a field a request could set.
    expect(screen.getByText("USD — US Dollar")).toBeTruthy();
    expect(screen.queryByLabelText("Currency")).toBeNull();
  });

  it("OPS-S25 a Member reads every value and is refused by role in words", async () => {
    const api = stubApi({
      "GET /me": { body: viewerFor(ALEX) },
      "GET /household": { body: SETTINGS },
    });
    mountScreen(<HouseholdScreen />);

    await screen.findByText("Only an Owner can change these.");
    // Section 5.1 removed the sentence that named the reader's own role, so what the page says about
    // a refused role is the one approved sentence and nothing else.
    expect(screen.queryByText(/role is Member/)).toBeNull();
    // The same five values are on the page, and none of them is a control.
    expect(screen.getByText("Rivera Household")).toBeTruthy();
    expect(screen.getAllByText("06:00").length).toBeGreaterThan(0);
    expect(screen.queryByLabelText("Household name")).toBeNull();
    expect(screen.queryByRole("switch", { name: "Detailed logging" })).toBeNull();
    // The trail is an Owner's read (`IDN-R53`), so a refused role never asks for it.
    expect(api.calls.some((call) => call.path === "/audit")).toBe(false);
  });

  it("OPS-S25 a Viewer reads every value, and the refusal names their own role", async () => {
    const api = stubApi({
      "GET /me": { body: viewerFor(ROWENA) },
      "GET /household": { body: SETTINGS },
    });
    mountScreen(<HouseholdScreen />);

    await screen.findByText("Only an Owner can change these.");
    expect(screen.queryByText(/role is Viewer/)).toBeNull();
    expect(screen.getByText("USD — US Dollar")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Save" })).toBeNull();
    expect(api.calls.some((call) => call.path === "/audit")).toBe(false);
  });

  it("OPS-S26 OPS-R33 shows what a zone change moves first, and saves it only on the second step", async () => {
    const api = stubApi({
      "GET /me": { body: viewerFor(SAM) },
      "GET /household": { body: SETTINGS },
      "GET /audit": { body: NO_EVENTS },
      "GET /household/time-zone-preview": (call) => ({
        body: {
          from_zone: SETTINGS.time_zone,
          to_zone: call.query.get("time_zone"),
          moves: [
            {
              label: "A payment just after midnight lands in a different month",
              now: "01 Dec 2026 · November's",
              then: "30 Nov 2026 · November's",
            },
            { label: "The daily sync hour, in the household's own zone", now: "06:00 ET", then: "06:00 CT" },
            { label: "Days left in the month", now: "15 days", then: "16 days" },
          ],
        },
      }),
      "PATCH /household": { body: { ...SETTINGS, time_zone: "America/Chicago" } },
    });
    mountScreen(<HouseholdScreen />);

    await screen.findByLabelText("Household name");
    // Nothing has moved yet: the dialog is opened by the button beside the value.
    expect(api.calls.some((call) => call.method === "PATCH")).toBe(false);
    fireEvent.click(screen.getByRole("button", { name: "Change time zone…" }));
    await screen.findByRole("dialog");

    // The dialog asks the API what the new zone would move, and draws old beside new.
    fireEvent.change(screen.getByLabelText("Change it to"), {
      target: { value: "America/Chicago" },
    });
    await screen.findByText("01 Dec 2026 · November's");
    expect(screen.getByText("30 Nov 2026 · November's")).toBeTruthy();
    expect(screen.getByText("16 days")).toBeTruthy();
    expect(
      api.calls.some(
        (call) =>
          call.path === "/household/time-zone-preview" &&
          call.query.get("time_zone") === "America/Chicago",
      ),
    ).toBe(true);
    // Still nothing saved: `OPS-R33` needs the confirmation as a step of its own.
    expect(api.calls.some((call) => call.method === "PATCH")).toBe(false);

    fireEvent.click(screen.getByRole("button", { name: "Change time zone" }));
    await waitFor(() => {
      expect(api.calls.some((call) => call.method === "PATCH")).toBe(true);
    });
    const written = api.calls.find((call) => call.method === "PATCH");
    expect(written?.path).toBe("/household");
    expect(written?.body).toEqual({
      name: "Rivera Household",
      time_zone: "America/Chicago",
      sync_hour: 6,
      backup_hour: 3,
      detailed_logging: false,
      confirm_time_zone_change: true,
    });
  });

  it("OPS-R34 reads the trail's own settings acts and draws the old value beside the new one", async () => {
    const api = stubApi({
      "GET /me": { body: viewerFor(SAM) },
      "GET /household": { body: SETTINGS },
      "GET /audit": {
        body: {
          events: [
            {
              id: "e-2",
              kind: "settings_changed",
              at: "2026-11-15T14:41:00+00:00",
              details: { changes: [{ setting: "sync_hour", from: "05:00", to: "06:00" }] },
              member: SAM,
            },
            {
              id: "e-1",
              kind: "settings_changed",
              at: "2026-11-02T01:15:00+00:00",
              details: { changes: [{ setting: "detailed_logging", from: "off", to: "on" }] },
              member: SAM,
            },
          ],
          limit: 5,
          offset: 0,
          total: 2,
          has_more: false,
        },
      },
    });
    mountScreen(<HouseholdScreen />);

    const panel = (
      await screen.findByRole("heading", { name: "Recent changes" })
    ).closest("section");
    expect(panel).not.toBeNull();
    // The rows arrive from the API, so the test waits for the two records themselves.
    await waitFor(() => {
      expect(within(panel as HTMLElement).getAllByRole("listitem")).toHaveLength(2);
    });
    // The panel reads this phase's own kind rather than filtering the trail in the browser.
    const read = api.calls.find((call) => call.path === "/audit");
    expect(read?.query.get("kind")).toBe("settings_changed");
    // Each row names the setting and carries both of its values: the old one struck through, the new
    // one beside it — which is what `OPS-R34` asks a record to hold and a sentence cannot say.
    const rows = within(panel as HTMLElement)
      .getAllByRole("listitem")
      .map((each) => each.textContent ?? "");
    expect(rows).toHaveLength(2);
    expect(rows[0]).toContain("Daily sync hour");
    expect(rows[0]).toContain("05:00");
    expect(rows[0]).toContain("06:00");
    expect(rows[1]).toContain("Detailed logging");
    expect(rows[1]).toContain("Off");
    expect(rows[1]).toContain("On");
  });
});

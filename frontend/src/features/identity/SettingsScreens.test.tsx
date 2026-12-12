/**
 * Settings → Profile & sessions, and Settings → Audit trail.
 *
 * The two screens a member reads about themselves, and the one only an active Owner may read at all.
 * What is proved here is that the sessions list names the session in use rather than offering it
 * (decision 7 of the approved mock sheet), that ending another session ends that one, and that the
 * audit trail is drawn from the kinds the API answers rather than from a sentence the API does not
 * send — with a refusal shown in the API's own words when a Member or a Viewer asks for it.
 */
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClientProvider } from "@tanstack/react-query";
import { RouterProvider, createMemoryRouter } from "react-router";

import { stubApi } from "../../test/apiFake";
import { mountScreen, testQueryClient } from "../../test/mount";
import { AuditScreen } from "./AuditScreen";
import { ProfileScreen } from "./ProfileScreen";


const SAM = {
  id: "m-1",
  login_name: "sam",
  display_name: "Sam Rivera",
  role: "OWNER",
  status: "ACTIVE",
  created_at: "2026-11-29T12:00:00+00:00",
};
const VIEWER = {
  household: {
    id: "h-1",
    name: "The Smiths",
    currency: "USD",
    time_zone: "UTC",
    created_at: "2026-11-29T12:00:00+00:00",
  },
  member: SAM,
  time_zone: "UTC",
};
const SESSIONS = {
  sessions: [
    {
      id: "s-1-this-one",
      created_at: "2026-11-29T12:00:00+00:00",
      last_seen_at: "2026-11-29T12:30:00+00:00",
      expires_at: "2026-12-29T12:00:00+00:00",
      current: true,
    },
    {
      id: "s-2-another-one",
      created_at: "2026-11-28T09:00:00+00:00",
      last_seen_at: "2026-11-28T10:00:00+00:00",
      expires_at: "2026-12-12T09:00:00+00:00",
      current: false,
    },
  ],
};

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the profile and sessions screen", () => {
  it("IDN-R43 names the session in use and offers to end the other one", async () => {
    const api = stubApi({
      "GET /me": { body: VIEWER },
      "GET /me/sessions": { body: SESSIONS },
      "DELETE /me/sessions/s-2-another-one": { status: 204 },
    });
    mountScreen(<ProfileScreen />);

    await screen.findByRole("heading", { name: "Where you are signed in" });
    expect(screen.getByText("This device")).toBeTruthy();
    // The session in use has no Sign out control beside it; the other has one.
    expect(screen.getAllByRole("button", { name: "Sign out" })).toHaveLength(2);
    // `IDN-S59`'s last clause, and the answer the user settled on 2026-12-12 — *"Signing a session out
    // does NOT count as removal."*: no confirmation stands between the press and the call.
    expect(screen.queryByRole("dialog")).toBeNull();

    fireEvent.click(screen.getAllByRole("button", { name: "Sign out" })[0] as HTMLElement);
    await waitFor(() => {
      expect(api.calls.some((call) => call.path === "/me/sessions/s-2-another-one")).toBe(true);
    });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(api.calls.find((call) => call.path === "/me/sessions/s-2-another-one")?.method).toBe(
      "DELETE",
    );
  });

  it("IDN-R18 sends the current and the new password, and says the other sessions ended", async () => {
    const api = stubApi({
      "GET /me": { body: VIEWER },
      "GET /me/sessions": { body: SESSIONS },
      "POST /me/password": { status: 204 },
    });
    mountScreen(<ProfileScreen />);

    await screen.findByRole("heading", { name: "Change password" });
    fireEvent.change(screen.getByLabelText("Current password"), {
      target: { value: "a-long-enough-passphrase" },
    });
    fireEvent.change(screen.getByLabelText("New password"), {
      target: { value: "a-different-long-passphrase" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Change my password" }));

    await waitFor(() => {
      expect(api.calls.some((call) => call.path === "/me/password")).toBe(true);
    });
    expect(api.calls.find((call) => call.path === "/me/password")?.body).toEqual({
      current_password: "a-long-enough-passphrase",
      new_password: "a-different-long-passphrase",
    });
    await screen.findByText(/Every other session of yours has ended/);
  });

  it("IDN-S58 IDN-R59 signs out, lands on the sign-in page, and keeps nothing of the member", async () => {
    // `IDN-R59`: the page's own Sign out is the same act as the member's menu offers, and both end at
    // the sign-in page with the cache emptied — so nothing read for the member who left can be shown to
    // the next one to sign in at this browser.
    const api = stubApi({
      "GET /me": { body: VIEWER },
      "GET /me/sessions": { body: SESSIONS },
      "POST /sign-out": { status: 204 },
    });
    const client = testQueryClient();
    render(
      <QueryClientProvider client={client}>
        <RouterProvider
          router={createMemoryRouter(
            [
              { path: "/settings/profile", element: <ProfileScreen /> },
              { path: "/sign-in", element: <span>the sign-in page</span> },
            ],
            { initialEntries: ["/settings/profile"] },
          )}
        />
      </QueryClientProvider>,
    );

    await screen.findByRole("heading", { name: "Where you are signed in" });
    // The screen has read the member, so the answer is cached, as every screen's answers are.
    expect(client.getQueryData(["me"])).toBeDefined();

    // Two controls say *Sign out*: the one beside the other sessions, and the page's own, which is
    // the act `IDN-S58` is about. The page's own is the last of them.
    const signOuts = screen.getAllByRole("button", { name: "Sign out" });
    fireEvent.click(signOuts[signOuts.length - 1] as HTMLElement);

    expect(await screen.findByText("the sign-in page")).toBeTruthy();
    expect(api.calls.some((call) => call.method === "POST" && call.path === "/sign-out")).toBe(true);
    expect(client.getQueryData(["me"])).toBeUndefined();
    expect(client.getQueryData(["me", "sessions"])).toBeUndefined();
  });
});

/** The filter names that travelled with a query, so a test can say which ones were sent. */
function filtersSent(query: URLSearchParams | undefined): string[] {
  return query === undefined ? [] : [...query.keys()];
}

describe("the audit trail screen", () => {
  // `OPS-R36`: the read is paged, so the answer carries the window and the total (`IDN-R51`). The
  // fixture names the same four facts the route answers, because the screen reads them.
  const EVENTS = {
    events: [
      {
        id: "e-2",
        kind: "role_change",
        at: "2026-11-29T12:30:00+00:00",
        details: { login_name: "alex", from: "MEMBER", to: "VIEWER" },
        member: SAM,
      },
      {
        id: "e-1",
        kind: "setup",
        at: "2026-11-29T12:00:00+00:00",
        details: { household_name: "The Smiths" },
        member: SAM,
      },
    ],
    limit: 20,
    offset: 0,
    total: 200,
    has_more: true,
  };


  it("IDN-R51 IDN-S47 reads each act as a sentence with the member and the time", async () => {
    const api = stubApi({
      "GET /me": { body: VIEWER },
      "GET /members": { body: { members: [SAM] } },
      "GET /audit": { body: EVENTS },
    });
    mountScreen(<AuditScreen />);

    await screen.findByText(/Sam Rivera changed alex's role from Member to Viewer/);
    expect(screen.getByText(/Sam Rivera created the household and the first Owner/)).toBeTruthy();
    // The order is the API's — newest first — and the screen does not sort what it is given.
    const shown = screen.getAllByRole("listitem").map((each) => each.textContent ?? "");
    expect(shown[0]).toContain("changed alex's role from Member to Viewer");
    expect(shown[0]).toContain("2026");
    expect(shown[1]).toContain("created the household and the first Owner");
    expect(api.calls.filter((call) => call.path === "/audit")).toHaveLength(1);
  });

  it("IDN-S49 shows the API's refusal to a Member or a Viewer, in the API's own words", async () => {
    stubApi({
      "GET /me": { body: VIEWER },
      "GET /members": { body: { members: [SAM] } },
      "GET /audit": {
        status: 403,
        body: { error: { code: "forbidden", message: "Only an Owner can read the Activity log." } },
      },
    });
    mountScreen(<AuditScreen />);

    await screen.findByText("Only an Owner can read the Activity log.");
    expect(screen.queryByRole("listitem")).toBeNull();
  });

  it("IDN-R53 narrows the trail by the kind of act and by the member behind it", async () => {
    const api = stubApi({
      "GET /me": { body: VIEWER },
      "GET /members": { body: { members: [SAM] } },
      "GET /audit": (call) => ({
        body: {
          events: call.query.get("kind") === "role_change" ? [EVENTS.events[0]] : EVENTS.events,
        },
      }),
    });
    mountScreen(<AuditScreen />);

    await screen.findByText(/Sam Rivera created the household and the first Owner/);
    fireEvent.change(screen.getByLabelText("Activity"), { target: { value: "role_change" } });

    await waitFor(() => {
      expect(screen.queryByText(/set up the household/)).toBeNull();
    });
    expect(api.calls.filter((call) => call.query.get("kind") === "role_change")).toHaveLength(1);

    fireEvent.change(screen.getByLabelText("Who"), { target: { value: "m-1" } });
    await waitFor(() => {
      expect(
        api.calls.some(
          (call) => call.query.get("kind") === "role_change" && call.query.get("member") === "m-1",
        ),
      ).toBe(true);
    });
    // The two selects are the ones the approved `audit.html` draws, and the window is the caller's:
    // `OPS-R36` asks the read to page, no requirement sets a page size, and the route requires one.
    const last = api.calls[api.calls.length - 1];
    expect(filtersSent(last?.query).sort()).toEqual(["kind", "limit", "member", "offset"]);
  });

  it("OPS-S28 OPS-R36 narrows the trail by the household's own days and pages through it", async () => {
    const api = stubApi({
      "GET /me": { body: VIEWER },
      "GET /members": { body: { members: [SAM] } },
      "GET /audit": (call) => ({
        body: {
          ...EVENTS,
          offset: Number(call.query.get("offset")),
          events: call.query.get("since") === null ? EVENTS.events : [EVENTS.events[1]],
        },
      }),
    });
    mountScreen(<AuditScreen />);

    await screen.findByText(/Sam Rivera created the household and the first Owner/);
    // The screen names the window, and the first page is the first twenty records.
    const first = api.calls.find((call) => call.path === "/audit");
    expect(first?.query.get("limit")).toBe("20");
    expect(first?.query.get("offset")).toBe("0");
    expect(screen.getByText(/Page 1 of 10/)).toBeTruthy();
    expect(screen.getByText(/2 rows of 200/)).toBeTruthy();

    fireEvent.change(screen.getByLabelText("From"), { target: { value: "2026-11-01" } });
    fireEvent.change(screen.getByLabelText("To"), { target: { value: "2026-11-15" } });
    fireEvent.click(screen.getByRole("button", { name: "Apply" }));
    await waitFor(() => {
      expect(
        api.calls.some(
          (call) =>
            call.query.get("since") === "2026-11-01" && call.query.get("until") === "2026-11-15",
        ),
      ).toBe(true);
    });
    // A date is the household's own (`SPD-R06`), so what travels is a date rather than an instant.
    expect(api.calls.some((call) => call.query.get("since") === "2026-11-01")).toBe(true);

    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    await waitFor(() => {
      expect(api.calls.some((call) => call.query.get("offset") === "20")).toBe(true);
    });
  });

  it("OPS-R36 reads the trail and offers no way to change a record", async () => {
    const api = stubApi({
      "GET /me": { body: VIEWER },
      "GET /members": { body: { members: [SAM] } },
      "GET /audit": { body: EVENTS },
    });
    mountScreen(<AuditScreen />);

    await screen.findByText(/Sam Rivera created the household and the first Owner/);
    // The whole page is filters and a pager: no control adds, edits or removes anything (`IDN-R52`).
    const controls = screen.getAllByRole("button").map((each) => each.textContent);
    expect(controls.sort()).toEqual(["Apply", "Clear", "Next", "Previous"]);
    expect(api.calls.every((call) => call.method === "GET")).toBe(true);
  });

  it("OPS-S27 OPS-R34 draws a settings change as the old value beside the new one", async () => {
    stubApi({
      "GET /me": { body: VIEWER },
      "GET /members": { body: { members: [SAM] } },
      "GET /audit": {
        body: {
          events: [
            {
              id: "e-3",
              kind: "settings_changed",
              at: "2026-11-15T14:41:00+00:00",
              details: { changes: [{ setting: "sync_hour", from: "05:00", to: "06:00" }] },
              member: SAM,
            },
          ],
          limit: 20,
          offset: 0,
          total: 1,
          has_more: false,
        },
      },
    });
    mountScreen(<AuditScreen />);

    await screen.findByText(/Sam Rivera changed the daily sync hour/);
    expect(screen.getByText("05:00")).toBeTruthy();
    expect(screen.getByText("06:00")).toBeTruthy();
  });

  it("draws the filters with every title on one line and the buttons on the controls' line", async () => {
    stubApi({
      "GET /me": { body: VIEWER },
      "GET /members": { body: { members: [SAM] } },
      "GET /audit": { body: EVENTS },
    });
    mountScreen(<AuditScreen />);
    await screen.findByText(/Sam Rivera created the household and the first Owner/);

    // No requirement covers where a control sits, and jsdom lays nothing out, so this holds the
    // *cause* of the filter bar standing level — `docs/mocks/phase-09-operations/audit.png` holds the
    // pixels. Laid out from the top rather than from the bottom, From and To — whose hints stand under
    // their dates — no longer lift their own titles above Activity and Who, and the two buttons stand
    // in a band as tall as an input, offset by a title's own line, so they sit on the controls' line.
    const apply = screen.getByRole("button", { name: "Apply" });
    const form = apply.closest("form") as HTMLElement;
    expect(form.className).toContain("items-start");
    expect(form.className).not.toContain("items-end");
    // Every title is the first thing in its field, so the four of them start on the same line.
    for (const name of ["Activity", "Who", "From", "To"]) {
      const title = within(form).getByText(name);
      const field = title.parentElement as HTMLElement;
      expect(field.firstElementChild).toBe(title);
      expect(field.className).toContain("flex-col");
    }
    // The buttons are 42px, the height of the control beside them, and stand where those controls do.
    const actions = apply.parentElement as HTMLElement;
    expect(actions.className).toContain("min-h-[2.625rem]");
    expect(actions.className).toContain("pt-6");
  });
});

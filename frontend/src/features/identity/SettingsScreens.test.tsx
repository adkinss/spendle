/**
 * Settings → Profile & sessions, and Settings → Audit trail.
 *
 * The two screens a member reads about themselves, and the one only an active Owner may read at all.
 * What is proved here is that the sessions list names the session in use rather than offering it
 * (decision 7 of the approved mock sheet), that ending another session ends that one, and that the
 * audit trail is drawn from the kinds the API answers rather than from a sentence the API does not
 * send — with a refusal shown in the API's own words when a Member or a Viewer asks for it.
 */
import { fireEvent, screen, waitFor } from "@testing-library/react";

import { stubApi } from "../../test/apiFake";
import { mountScreen } from "../../test/mount";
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
    expect(screen.getByText("You are here")).toBeTruthy();
    // The session in use has no End control beside it; the other has one.
    expect(screen.getAllByRole("button", { name: "End this session" })).toHaveLength(1);

    fireEvent.click(screen.getByRole("button", { name: "End this session" }));
    await waitFor(() => {
      expect(api.calls.some((call) => call.path === "/me/sessions/s-2-another-one")).toBe(true);
    });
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

    await screen.findByRole("heading", { name: "Change your password" });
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
});

/** The filter names that travelled with a query, so a test can say which ones were sent. */
function filtersSent(query: URLSearchParams | undefined): string[] {
  return query === undefined ? [] : [...query.keys()];
}

describe("the audit trail screen", () => {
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
  };

  it("IDN-R51 IDN-S47 reads each act as a sentence with the member and the time", async () => {
    const api = stubApi({
      "GET /me": { body: VIEWER },
      "GET /members": { body: { members: [SAM] } },
      "GET /audit": { body: EVENTS },
    });
    mountScreen(<AuditScreen />);

    await screen.findByText(/Sam Rivera changed a member's role/);
    expect(screen.getByText(/Sam Rivera set up the household/)).toBeTruthy();
    // The order is the API's — newest first — and the screen does not sort what it is given.
    const shown = screen.getAllByRole("listitem").map((each) => each.textContent ?? "");
    expect(shown[0]).toContain("changed a member's role");
    expect(shown[0]).toContain("2026");
    expect(shown[1]).toContain("set up the household");
    expect(api.calls.filter((call) => call.path === "/audit")).toHaveLength(1);
  });

  it("IDN-S49 shows the API's refusal to a Member or a Viewer, in the API's own words", async () => {
    stubApi({
      "GET /me": { body: VIEWER },
      "GET /members": { body: { members: [SAM] } },
      "GET /audit": {
        status: 403,
        body: { error: { code: "forbidden", message: "a MEMBER may not read the audit trail" } },
      },
    });
    mountScreen(<AuditScreen />);

    await screen.findByText("a MEMBER may not read the audit trail");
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

    await screen.findByText(/Sam Rivera set up the household/);
    fireEvent.change(screen.getByLabelText("Kind of act"), { target: { value: "role_change" } });

    await waitFor(() => {
      expect(screen.queryByText(/set up the household/)).toBeNull();
    });
    expect(api.calls.filter((call) => call.query.get("kind") === "role_change")).toHaveLength(1);

    fireEvent.change(screen.getByLabelText("Member"), { target: { value: "m-1" } });
    await waitFor(() => {
      expect(
        api.calls.some(
          (call) => call.query.get("kind") === "role_change" && call.query.get("member") === "m-1",
        ),
      ).toBe(true);
    });
    // The two selects are the ones the approved `audit.html` draws, and nothing else is sent.
    const last = api.calls[api.calls.length - 1];
    expect(filtersSent(last?.query).sort()).toEqual(["kind", "member"]);
  });
});

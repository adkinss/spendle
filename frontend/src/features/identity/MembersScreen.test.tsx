/**
 * Settings → Members, over the stubbed API: the acts an Owner performs there, and the one thing the
 * spec requires of the list itself.
 *
 * `IDN-S46` is the first test: one `ACTIVE` and one `DEACTIVATED` member are distinguishable by their
 * text and not by colour alone. What this file cannot prove is what the page looks like; the mocks of
 * `docs/mocks/phase-01-identity/` are what check that, and the phone captures are the evidence for the
 * layout rule.
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { callsTo, stubApi } from "../../test/apiFake";
import { mountScreen } from "../../test/mount";
import { MembersScreen } from "./MembersScreen";

const SAM = {
  id: "m-1",
  login_name: "sam",
  display_name: "Sam Rivera",
  role: "OWNER",
  status: "ACTIVE",
  created_at: "2026-11-29T12:00:00+00:00",
};
const ALEX = {
  id: "m-2",
  login_name: "alex",
  display_name: "Alex Chen",
  role: "MEMBER",
  status: "DEACTIVATED",
  created_at: "2026-11-29T12:05:00+00:00",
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
const INVITATION = {
  id: "i-1",
  role: "MEMBER",
  state: "PENDING",
  created_by: "m-1",
  created_at: "2026-12-12T12:00:00+00:00",
  expires_at: "2026-12-19T12:00:00+00:00",
};

function theScreen(
  routes: Record<string, Parameters<typeof stubApi>[0][string]> = {},
): ReturnType<typeof stubApi> {
  return stubApi({
    "GET /me": { body: VIEWER },
    "GET /members": { body: { members: [SAM, ALEX] } },
    "GET /invites": { body: { invitations: [] } },
    "GET /reset-requests": { body: { requests: [] } },
    ...routes,
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the members screen", () => {
  it("IDN-S46 tells an active member and a deactivated one apart by their text, not by colour", async () => {
    theScreen();
    mountScreen(<MembersScreen />);

    // The rows carry the status in words, so the state survives greyscale (`SPD-R34`, `IDN-R47`).
    const samRow = (await screen.findByText("Sam Rivera")).closest("tr");
    const alexRow = (await screen.findByText("Alex Chen")).closest("tr");
    expect(samRow?.textContent).toContain("Active");
    expect(samRow?.textContent).not.toContain("Deactivated");
    expect(alexRow?.textContent).toContain("Deactivated");
    expect(alexRow?.textContent).not.toContain("Active");
    // The two rows say different things, which is the whole of what `IDN-S46` asks.
    expect(samRow?.textContent).not.toBe(alexRow?.textContent);
    // The status is a word in the row's own text, not a colour: the word is found in that row, and
    // the word "Active" is nowhere in the deactivated member's row at all.
    expect(within(samRow as HTMLElement).getAllByText("Active").length).toBeGreaterThan(0);
    expect(within(alexRow as HTMLElement).getAllByText("Deactivated").length).toBeGreaterThan(0);
  });

  it("IDN-R44 deactivates the member whose control was pressed, and only that one", async () => {
    const api = theScreen({
      "POST /members/m-1/deactivate": { body: { ...SAM, status: "DEACTIVATED" } },
    });
    mountScreen(<MembersScreen />);

    const samRow = (await screen.findByText("Sam Rivera")).closest("tr");
    fireEvent.click(within(samRow as HTMLElement).getByRole("button", { name: "Deactivate" }));
    // `IDN-R60`: the row's own control sends nothing, and the confirmation's own press is the act.
    fireEvent.click(
      within(screen.getByRole("dialog")).getByRole("button", { name: "Deactivate Sam" }),
    );

    await waitFor(() => {
      expect(api.calls.some((call) => call.path === "/members/m-1/deactivate")).toBe(true);
    });
    const written = api.calls.find((call) => call.path === "/members/m-1/deactivate");
    expect(written?.method).toBe("POST");
    // A deactivated member offers the way back (`IDN-R46`), never the act again.
    await waitFor(() => {
      const alexRow = screen.getByText("Alex Chen").closest("tr");
      expect(within(alexRow as HTMLElement).getByRole("button", { name: "Reactivate" })).toBeTruthy();
    });
  });

  it("IDN-R10 shows the API's own refusal when the last Owner tries to deactivate himself", async () => {
    theScreen({
      "POST /members/m-1/deactivate": {
        status: 409,
        body: {
          error: {
            code: "self_change",
            message: "A member may not change their own role or deactivate themselves.",
          },
        },
      },
    });
    mountScreen(<MembersScreen />);

    const samRow = (await screen.findByText("Sam Rivera")).closest("tr");
    fireEvent.click(within(samRow as HTMLElement).getByRole("button", { name: "Deactivate" }));
    // `IDN-R60`, decision 4 of the amendment: the refusal is read inside the confirmation that asked
    // for the act, so the dialog stands while its own sentence is on it.
    fireEvent.click(
      within(screen.getByRole("dialog")).getByRole("button", { name: "Deactivate Sam" }),
    );

    await waitFor(() => {
      expect(
        screen.getByText("A member may not change their own role or deactivate themselves."),
      ).toBeTruthy();
    });
  });

  it("IDN-R19 shows an invitation's link once, with the address a member copies", async () => {
    theScreen({
      "POST /invites": {
        status: 201,
        body: {
          invitation: {
            id: "i-1",
            role: "MEMBER",
            state: "PENDING",
            created_by: "m-1",
            created_at: "2026-11-29T12:00:00+00:00",
            expires_at: "2026-12-06T12:00:00+00:00",
          },
          token: "an-invite-token",
        },
      },
    });
    mountScreen(<MembersScreen />);

    await screen.findByRole("heading", { name: "Members" });
    fireEvent.click(screen.getByRole("button", { name: "Create invite link" }));

    await waitFor(() => {
      expect(screen.getByText(/\/invite\/an-invite-token/)).toBeTruthy();
    });
    // The link is said to be shown once, in section 5.4's own words, and the expiry is named rather
    // than drawn as a colour.
    expect(screen.getByText(/Copy it now/)).toBeTruthy();
    expect(screen.getByText(/Dec 6, 2026/)).toBeTruthy();
  });

  it("IDN-S59 IDN-R60 asks before a member is deactivated and before an invitation is revoked, and sends nothing itself", async () => {
    // The scenario's own halves are read off the screen rather than off the call: the member's row still
    // reads *Active* and the invitation still reads *waiting* until each confirmation's own press is made,
    // and then the list answers with what the API did. The scenario's last clause — a session signed out
    // with no confirmation, because that act removes nothing from the household — is proved where the
    // sessions stand, in `SettingsScreens.test.tsx`'s `IDN-R43` test, because this screen draws no session.
    const alex = { ...ALEX, status: "ACTIVE" };
    let deactivated = false;
    let revoked = false;
    const api = theScreen({
      "GET /members": () => ({
        body: { members: [SAM, deactivated ? { ...alex, status: "DEACTIVATED" } : alex] },
      }),
      "GET /invites": () => ({
        body: { invitations: [revoked ? { ...INVITATION, state: "REVOKED" } : INVITATION] },
      }),
      "POST /members/m-2/deactivate": () => {
        deactivated = true;
        return { body: { ...alex, status: "DEACTIVATED" } };
      },
      "POST /invites/i-1/revoke": () => {
        revoked = true;
        return { body: { ...INVITATION, state: "REVOKED" } };
      },
    });
    mountScreen(<MembersScreen />);
    await screen.findByText("Alex Chen");

    // *Deactivate* sends nothing itself: the member is still active and a confirmation names them.
    const alexRow = (): HTMLElement => screen.getByText("Alex Chen").closest("tr") as HTMLElement;
    fireEvent.click(within(alexRow()).getByRole("button", { name: "Deactivate" }));
    expect(callsTo(api.calls, "/members/m-2/deactivate").length).toBe(0);
    expect(within(alexRow()).getByText("Active")).toBeTruthy();
    let dialog = screen.getByRole("dialog");
    expect(within(dialog).getByText("Deactivate Alex Chen?")).toBeTruthy();
    // The member's records are said to stay, which is `IDN-R47`'s own promise.
    expect(within(dialog).getByText(/Alex keeps every transaction/)).toBeTruthy();

    // A cancelled confirmation sends nothing and leaves everything exactly as it was.
    fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(callsTo(api.calls, "/members/m-2/deactivate").length).toBe(0);
    expect(within(alexRow()).getByText("Active")).toBeTruthy();

    // The confirmation's own press is the act, and the row reads what the API answered.
    fireEvent.click(within(alexRow()).getByRole("button", { name: "Deactivate" }));
    fireEvent.click(
      within(screen.getByRole("dialog")).getByRole("button", { name: "Deactivate Alex" }),
    );
    await waitFor(() => {
      expect(callsTo(api.calls, "/members/m-2/deactivate").length).toBe(1);
    });
    await waitFor(() => {
      expect(within(alexRow()).getByRole("button", { name: "Reactivate" })).toBeTruthy();
    });

    // *Revoke* sends nothing itself either: the link still works and the confirmation names the
    // invitation, by the facts the API keeps about one — its role, its state and its expiry (`IDN-R20`).
    // The list's own line is read inside its panel, so the confirmation's copy of it is not mistaken
    // for the invitation still standing.
    const invitations = (): HTMLElement =>
      screen.getByRole("heading", { name: "Invitations" }).closest("div") as HTMLElement;
    fireEvent.click(screen.getByRole("button", { name: "Revoke" }));
    expect(callsTo(api.calls, "/invites/i-1/revoke").length).toBe(0);
    expect(within(invitations()).getByText(/waiting/)).toBeTruthy();
    dialog = screen.getByRole("dialog");
    expect(within(dialog).getByText("Revoke this invitation?")).toBeTruthy();
    expect(within(dialog).getByText(/Member · waiting · expires Dec 19, 2026/)).toBeTruthy();

    // A cancelled confirmation sends nothing, and the link still works.
    fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(callsTo(api.calls, "/invites/i-1/revoke").length).toBe(0);
    expect(within(invitations()).getByText(/waiting/)).toBeTruthy();

    // The confirmation's own press is the act, and the invitation's link stops working at once.
    fireEvent.click(screen.getByRole("button", { name: "Revoke" }));
    fireEvent.click(
      within(screen.getByRole("dialog")).getByRole("button", { name: "Revoke the invitation" }),
    );
    await waitFor(() => {
      expect(callsTo(api.calls, "/invites/i-1/revoke").length).toBe(1);
    });
    await waitFor(() => {
      expect(within(invitations()).getByText(/revoked/)).toBeTruthy();
    });
    // A revoked invitation offers no second revoke (`IDN-R22`).
    expect(screen.queryByRole("button", { name: "Revoke" })).toBeNull();
  });
});

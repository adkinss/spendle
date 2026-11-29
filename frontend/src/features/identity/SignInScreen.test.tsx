/**
 * The screens around signing in: sign-in itself, the reset ask beside it, and the two link pages.
 *
 * `IDN-R34` is the whole reason this file exists: an unknown login name, a wrong password and a
 * deactivated member must read identically, so the API's one sentence is shown as a banner rather
 * than under a field, and the ask of `IDN-R31` answers the same sentence whether or not the login
 * name exists.
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { stubApi } from "../../test/apiFake";
import { mountScreen } from "../../test/mount";
import { JoinScreen, NewPasswordScreen } from "./LinkScreens";
import { SignInScreen } from "./SignInScreen";

const REFUSED =
  "Those details did not work. The login name or the password did not match, or that member is not" +
  " active. Nothing was changed.";

const ASK_ANSWER =
  "If that login name belongs to a member of this household, an Owner can create a reset link for" +
  " them. Spendle sends no email, so ask an Owner directly if nothing arrives.";

const PASSWORD = "a-long-enough-passphrase";

afterEach(() => {
  vi.unstubAllGlobals();
});

/** One refused attempt, and the one banner it shows. */
async function attempt(loginName: string, password: string, status = 401): Promise<string> {
  const api = stubApi({
    "POST /sign-in": {
      status,
      body: { error: { code: "sign_in_refused", message: REFUSED } },
    },
  });
  mountScreen(<SignInScreen />);

  // The screen has two forms — sign in, and the reset ask beside it — and both have a login name
  // field, so the fields are found inside the form being filled.
  await screen.findByRole("heading", { name: "Sign in" });
  const form = screen.getByRole("button", { name: "Sign in" }).closest("form");
  fireEvent.change(within(form as HTMLFormElement).getByLabelText("Login name"), {
    target: { value: loginName },
  });
  fireEvent.change(within(form as HTMLFormElement).getByLabelText("Password"), {
    target: { value: password },
  });
  fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

  const shown = await screen.findByRole("status");
  expect(api.calls.filter((call) => call.method === "POST")).toHaveLength(1);
  return shown.textContent ?? "";
}

describe("the sign-in screen", () => {
  it("IDN-S30 IDN-R34 answers an unknown login name with the one sentence", async () => {
    expect(await attempt("nobody", PASSWORD)).toContain(REFUSED);
  });

  it("IDN-S30 IDN-R34 answers a wrong password with the same sentence", async () => {
    expect(await attempt("sam", "the-wrong-passphrase")).toContain(REFUSED);
  });

  it("IDN-S30 IDN-R34 answers a deactivated member with the same sentence", async () => {
    expect(await attempt("rowena", PASSWORD)).toContain(REFUSED);
  });

  it("IDN-S31 IDN-R35 answers a locked attempt with the same sentence too", async () => {
    expect(await attempt("sam", PASSWORD)).toContain(REFUSED);
  });

  it("IDN-R31 IDN-S26 records the ask and answers the same sentence, whatever the login name", async () => {
    const api = stubApi({
      "POST /reset-asks": { body: { status: "asked", message: ASK_ANSWER } },
    });
    mountScreen(<SignInScreen />);

    await screen.findByRole("heading", { name: "Ask for a reset link" });
    const asking = screen
      .getByRole("button", { name: "Ask for a reset link" })
      .closest("div")
      ?.parentElement;
    fireEvent.change(within(asking as HTMLElement).getByLabelText("Login name"), {
      target: { value: "rowena" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ask for a reset link" }));

    await waitFor(() => {
      expect(screen.getByText(ASK_ANSWER)).toBeTruthy();
    });
    // The ask carries no session and no token: the member asking cannot sign in (`IDN-R31`).
    expect(api.calls[0]?.path).toBe("/reset-asks");
    expect(api.calls[0]?.body).toEqual({ login_name: "rowena" });
    expect(api.calls[0]?.headers.get("X-CSRF-Token")).toBeNull();
  });
});

describe("the link pages", () => {
  it("IDN-R23 asks a member joining for the three facts and posts them with no token", async () => {
    const api = stubApi({
      "GET /invite-links/a-link-token": {
        body: {
          household_name: "The Smiths",
          role: "MEMBER",
          expires_at: "2026-12-06T12:00:00+00:00",
        },
      },
      "POST /invite-links/a-link-token/accept": {
        status: 201,
        body: { member: { id: "m-3" }, csrf_token: "the-session-token" },
      },
    });
    mountScreen(<JoinScreen />, { at: "/invite/a-link-token", route: "/invite/:inviteToken" });

    await screen.findByRole("heading", { name: "Join the The Smiths household" });
    fireEvent.change(screen.getByLabelText("Display name"), { target: { value: "Alex Chen" } });
    fireEvent.change(screen.getByLabelText("Login name"), { target: { value: "alex" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "twelve-chars" } });
    fireEvent.click(screen.getByRole("button", { name: "Join the household" }));

    await waitFor(() => {
      expect(api.calls.some((call) => call.path.endsWith("/accept"))).toBe(true);
    });
    const accepted = api.calls.find((call) => call.path.endsWith("/accept"));
    expect(accepted?.body).toEqual({
      display_name: "Alex Chen",
      login_name: "alex",
      password: "twelve-chars",
    });
    // `IDN-R41`: no session exists yet, so there is no token to carry and none is invented.
    expect(accepted?.headers.get("X-CSRF-Token")).toBeNull();
  });

  it("IDN-R24 gives the one page to a link that cannot be used, and says nothing about why", async () => {
    stubApi({
      "GET /invite-links/a-dead-token": {
        status: 404,
        body: { error: { code: "link_refused", message: "This link cannot be used." } },
      },
    });
    mountScreen(<JoinScreen />, { at: "/invite/a-dead-token", route: "/invite/:inviteToken" });

    await screen.findByRole("heading", { name: "This link cannot be used" });
    // The refusal is the API's one sentence, in the banner, and the banner names no cause: nothing
    // says whether the token was unknown, expired, revoked or already used.
    const said = screen.getByText("This link cannot be used.").closest("div");
    expect(said?.textContent).toContain("This link cannot be used.");
    expect(said?.textContent).not.toMatch(/unknown|expired|revoked|already used/i);
    // And there is the way on, which is all a member who followed a dead link can do.
    expect(screen.getByRole("button", { name: "Go to sign-in" })).toBeTruthy();
  });

  it("IDN-R29 asks for the new password twice and refuses a form where the two disagree", async () => {
    const api = stubApi({
      "GET /reset-links/a-reset-token": {
        body: {
          household_name: "The Smiths",
          display_name: "Rowena Alvarez",
          expires_at: "2026-11-29T13:00:00+00:00",
        },
      },
      "POST /reset-links/a-reset-token": {
        body: { member: { id: "m-2" }, csrf_token: "the-session-token" },
      },
    });
    mountScreen(<NewPasswordScreen />, { at: "/reset/a-reset-token", route: "/reset/:resetToken" });

    await screen.findByRole("heading", { name: "Choose a new password" });
    fireEvent.change(screen.getByLabelText("New password"), {
      target: { value: "a-brand-new-passphrase" },
    });
    fireEvent.change(screen.getByLabelText("Repeat the new password"), {
      target: { value: "a-brand-new-passphrase-typo" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Set the password and sign in" }));

    await screen.findByText("The two passwords are not the same.");
    expect(api.calls.some((call) => call.method === "POST")).toBe(false);

    // When they agree, the password is set and the member is signed in.
    fireEvent.change(screen.getByLabelText("Repeat the new password"), {
      target: { value: "a-brand-new-passphrase" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Set the password and sign in" }));

    await waitFor(() => {
      expect(api.calls.some((call) => call.method === "POST")).toBe(true);
    });
    const posted = api.calls.find((call) => call.method === "POST");
    expect(posted?.body).toEqual({ new_password: "a-brand-new-passphrase" });
  });
});

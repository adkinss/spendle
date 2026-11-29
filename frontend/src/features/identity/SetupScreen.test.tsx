/**
 * The setup screen, and the two states it can be in (`IDN-S01` to `S07`).
 *
 * The real screen over a stubbed API, driven through its own route: what is proved is that the form
 * asks for the facts `IDN-R02` names, that a refused value is shown under the field the API named,
 * that a second visitor meets the closed state, and that the submission carries the token the page
 * was served (`IDN-R41`) — which is the whole of what this screen promises.
 */
import { fireEvent, screen, waitFor } from "@testing-library/react";

import { stubApi, type ApiCall } from "../../test/apiFake";
import { mountScreen } from "../../test/mount";
import { SetupScreen } from "./SetupScreen";

const PAGE = {
  open: true,
  currency: "USD",
  time_zone: "America/New_York",
  csrf_token: "the-setup-token",
};

afterEach(() => {
  vi.unstubAllGlobals();
});

/** The four facts `IDN-R02` asks for, typed into the fields the labels name. */
function fillTheForm(overrides: Record<string, string> = {}): void {
  const fields: Record<string, string> = {
    "Household name": "The Smiths",
    "Your login name": "sam",
    "Your display name": "Sam",
    Password: "a-long-enough-passphrase",
    ...overrides,
  };
  for (const [label, value] of Object.entries(fields)) {
    fireEvent.change(screen.getByLabelText(label), { target: { value } });
  }
}

describe("the setup screen", () => {
  it("IDN-S02 asks for the four facts and creates the household with the token the page was served", async () => {
    const api = stubApi({
      "GET /setup": { body: PAGE },
      "POST /setup": {
        status: 201,
        body: { member: { id: "m-1" }, csrf_token: "the-session-token" },
      },
    });
    mountScreen(<SetupScreen />);

    await screen.findByRole("heading", { name: "Set up your household" });
    // `IDN-R03`: the currency is text with the reason, never a control that cannot be used.
    expect(screen.getByText("US dollars (USD)")).toBeTruthy();
    expect(screen.getByText("Fixed in this version")).toBeTruthy();

    await fillTheForm();
    fireEvent.click(screen.getByRole("button", { name: "Create the household" }));

    await waitFor(() => {
      expect(api.calls.some((call) => call.method === "POST")).toBe(true);
    });
    const submitted: ApiCall | undefined = api.calls.find((call) => call.method === "POST");
    expect(submitted?.path).toBe("/setup");
    expect(submitted?.headers.get("X-CSRF-Token")).toBe("the-setup-token");
    expect(submitted?.body).toEqual({
      household_name: "The Smiths",
      time_zone: "America/New_York",
      login_name: "sam",
      display_name: "Sam",
      password: "a-long-enough-passphrase",
    });
  });

  it("IDN-S05 marks the login name the API refused, and says the rule there", async () => {
    stubApi({
      "GET /setup": { body: PAGE },
      "POST /setup": {
        status: 422,
        body: {
          error: {
            code: "invalid_login_name",
            message: "A login name is 3 to 64 characters, using letters, digits, dot, dash or underscore.",
            field: "login_name",
          },
        },
      },
    });
    mountScreen(<SetupScreen />);

    await screen.findByRole("heading", { name: "Set up your household" });
    fillTheForm({ "Your login name": "ab" });
    fireEvent.click(screen.getByRole("button", { name: "Create the household" }));

    await waitFor(() => {
      expect(
        screen.getByText(/A login name is 3 to 64 characters/, { exact: false }),
      ).toBeTruthy();
    });
    // The field itself is marked, and the shape of the mark is beside the words rather than instead.
    expect(screen.getByLabelText("Your login name").className).toContain("border-alert");
    expect(screen.getByLabelText("Household name").className).not.toContain("border-alert");
  });

  it("IDN-S03 says the instance is already set up once the route refuses", async () => {
    stubApi({
      "GET /setup": {
        status: 409,
        body: {
          error: { code: "setup_already_done", message: "This instance has already been set up." },
        },
      },
    });
    mountScreen(<SetupScreen />);

    await screen.findByRole("heading", { name: "Spendle is already set up" });
    expect(screen.getByRole("button", { name: "Go to sign-in" })).toBeTruthy();
    // The form is gone, because there is nothing to set up any more.
    expect(screen.queryByLabelText("Household name")).toBeNull();
  });
});

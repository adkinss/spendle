/**
 * The payload preview: `LLM-R04`, `LLM-R12` to `LLM-R16` and `D34`, as the approved `preview.html`
 * draws them.
 *
 * The dialog opens from the settings page it belongs to, so every test here drives the real page and
 * the real route: *Review and turn on…* is the first step of turning AI summaries on, and *Turn on* is
 * the second. What no capture can prove: that the body is drawn as the exact text a call sends
 * (`LLM-R14`), that the caption names the address it would be posted to and the digest of the body,
 * that the two lists name what is in it and what is never in it (`LLM-R13`), that the instruction sent
 * beside it is shown (`LLM-R16`), that confirming carries the fingerprint of the body that was seen
 * (`LLM-R04`, `D34`), that a body which has moved is refused rather than turned on against, and that
 * cancelling turns nothing on at all.
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { settingsRoutes } from "../identity/routes";
import { callsTo, stubApi, type Reply } from "../../test/apiFake";
import { THE_VIEWER } from "../../test/dashboard";
import {
  NARRATION_OFF,
  NARRATION_ON,
  NO_CALLS,
  THE_BODY,
  THE_FINGERPRINT,
  THE_INSTRUCTION,
  THE_PREVIEW,
} from "../../test/narration";
import { mount } from "../../test/mount";

/** Every route the page reads, with whatever a test wants to say about the preview. */
function theApi(overrides: Record<string, Reply> = {}): Record<string, Reply> {
  return {
    "GET /me": { body: THE_VIEWER },
    "GET /narration/settings": { body: NARRATION_OFF },
    "GET /narration/calls": { body: NO_CALLS },
    "GET /audit": { body: { events: [], limit: 5, offset: 0, total: 0, has_more: false } },
    "GET /narration/preview": { body: THE_PREVIEW },
    ...overrides,
  };
}

/** `LLM-R01`, `LLM-R14`: AI summaries off with a service address saved, and the picture the dialog draws
 *  of a call: the address is one an Owner has set, which is the state they turn them on from. */
const OFF_WITH_AN_ADDRESS = {
  ...NARRATION_OFF,
  base_url: "https://api.example.com/v1",
  model: "example-small",
};

/** The page, with the dialog opened the way an Owner opens it: by asking to review what would be sent. */
async function openTheDialog(
  overrides: Record<string, Reply> = {},
): Promise<{ calls: ReturnType<typeof stubApi>["calls"]; dialog: HTMLElement }> {
  const calls = stubApi(theApi(overrides)).calls;
  mount([settingsRoutes], { at: "/settings/narration" });
  await screen.findByRole("heading", { name: "AI summaries" });
  fireEvent.click(screen.getByRole("button", { name: "Review and turn on…" }));
  const dialog = await screen.findByRole("dialog");
  // The body is read when the dialog opens, so the dialog is ready when its own read has answered.
  await within(dialog).findByTestId("the-payload-body");
  return { calls, dialog };
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the payload preview", () => {
  it("LLM-S09 the dialog draws the exact body, as the text a call sends", async () => {
    const { dialog } = await openTheDialog({
      "GET /narration/settings": { body: OFF_WITH_AN_ADDRESS },
    });

    // `LLM-R14`: what an Owner confirms is the body itself rather than a rendering of it, so the text
    // the dialog holds is the text byte for byte — line breaks and all (`LLM-R15`).
    const body = within(dialog).getByTestId("the-payload-body");
    expect(body.textContent).toBe(THE_BODY);
    // The caption names where the body would go and the digest of it, with no sentence around them.
    expect(within(dialog).getByText(/What is sent/)).toBeDefined();
    expect(
      within(dialog).getByText(/POST https:\/\/api\.example\.com\/v1\/chat\/completions/),
    ).toBeDefined();
    // `D34`: the fingerprint beside it is the one the enable request has to carry back.
    expect(within(dialog).getByText(/9f2c1d84a6be7c0e/)).toBeDefined();
    expect(THE_FINGERPRINT.startsWith("9f2c1d84a6be7c0e")).toBe(true);
  });

  it("LLM-S10 the dialog names what is in the body and what is never in it", async () => {
    const { dialog } = await openTheDialog();

    // `LLM-R12`, `LLM-R13`: the two lists are the words section 5.14 gives them.
    expect(within(dialog).getByText("What is in it")).toBeDefined();
    expect(within(dialog).getByText("What is never in it")).toBeDefined();
    expect(within(dialog).getByText("Sent with it, as the instruction")).toBeDefined();
    // `LLM-R12`: the four things the body is built from, and nothing else.
    for (const inTheBody of [
      "the month's category totals",
      "the forecast's period figures, each with its label",
      "each confirmed bill's category, amount and due date",
      "each open insight's rule, severity and figures",
    ]) {
      expect(within(dialog).getByText(inTheBody)).toBeDefined();
    }
    // `LLM-R13`: and the four kinds of thing it may never hold.
    for (const neverInIt of [
      "a transaction description, a payee or a note",
      "an account name or an institution name",
      "a member's name or a login name",
      "a balance, an internal id or a credential",
    ]) {
      expect(within(dialog).getByText(neverInIt)).toBeDefined();
    }
    // The body itself holds no merchant, no bill name and no insight sentence (the amendment of
    // 2026-12-06): a bill goes out as its category, its amount and its due date.
    expect(THE_BODY).not.toContain("Broadband");
    expect(THE_BODY).not.toContain("raised from");
  });

  it("LLM-R16 the instruction sent with the body is drawn beside it", async () => {
    const { dialog } = await openTheDialog();

    // The requirement tells the model to use no figure other than those in the body, and the Owner
    // reads the very words that will be sent — the whole of them, as the text they are.
    expect(within(dialog).getByTestId("the-instruction").textContent).toBe(THE_INSTRUCTION);
    expect(THE_INSTRUCTION).toContain("Use only the figures in the JSON body below");
  });

  it("LLM-S04 confirming carries the fingerprint of the body that was seen, and turns narration on", async () => {
    // The settings read answers as the server would after the write: the switch is the one thing the
    // confirmation moves, so the page behind the dialog is what says it worked.
    let turnedOn = false;
    const { calls, dialog } = await openTheDialog({
      "GET /narration/settings": () => ({ body: turnedOn ? NARRATION_ON : NARRATION_OFF }),
      "PATCH /narration/settings": () => {
        turnedOn = true;
        return { body: NARRATION_ON };
      },
    });

    fireEvent.click(within(dialog).getByRole("button", { name: "Turn on" }));

    // `LLM-R04`, `D34`: the switch is turned on by the confirmation, and what it carries is the digest
    // of the body the Owner was shown rather than a bare `true`.
    await waitFor(() => {
      const written = callsTo(calls, "/narration/settings").filter(
        (one) => one.method === "PATCH",
      );
      expect(written).toHaveLength(1);
      expect(written[0]?.body).toEqual({
        enabled: true,
        previewed_fingerprint: THE_FINGERPRINT,
      });
    });
    // And the page is what says it: narration is on, and the dialog has gone.
    expect(await screen.findByText("AI summaries are on.")).toBeDefined();
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("LLM-S04 a body that has moved is refused, and the dialog says so rather than turning it on", async () => {
    const { calls, dialog } = await openTheDialog({
      "PATCH /narration/settings": {
        status: 409,
        body: {
          error: {
            code: "payload_preview_not_confirmed",
            field: "enabled",
            message:
              "Your figures have changed since that preview, so the request that would be sent is " +
              "not the one you confirmed: look at the new one and confirm it.",
          },
        },
      },
    });

    fireEvent.click(within(dialog).getByRole("button", { name: "Turn on" }));

    // `LLM-R04`: the refusal is the rule's own words, the dialog stays where the Owner can read them,
    // and narration stays off.
    expect(
      await within(dialog).findByText(/have changed since that preview/),
    ).toBeDefined();
    expect(callsTo(calls, "/narration/settings").filter((one) => one.method === "PATCH")).toHaveLength(1);
    expect(screen.getByText(/AI summaries are off/)).toBeDefined();
  });

  it("LLM-R04 cancelling turns nothing on", async () => {
    const { calls, dialog } = await openTheDialog();

    fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));

    // Nothing is written by looking at the payload, and the switch is where it was (`LLM-R01`).
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(callsTo(calls, "/narration/settings").filter((one) => one.method === "PATCH")).toHaveLength(0);
    expect(screen.getByText(/AI summaries are off/)).toBeDefined();
  });
});

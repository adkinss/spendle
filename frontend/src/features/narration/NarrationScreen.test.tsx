/**
 * Settings → AI summaries: the four settings of `LLM-R03`, who may change them, and the record each call
 * leaves.
 *
 * Every test mounts the real settings route table at `/settings/narration`, so what is proven is that
 * the section is a page of Settings and not a placeholder: it is reached from the sub-navigation
 * (`SettingsLayout`), it reads through the area's own client, and it draws the words of the approved
 * `settings.html` and `calls.html`. What no capture can prove: that narration **off** says nothing has
 * been sent (`LLM-S01`); that a Member reads every setting with nothing on it that could change one and
 * the key's own state not drawn at all (`LLM-S02`, `LLM-R02`); that a saved key is said to be saved
 * and never drawn (`LLM-S05`); that a refused address is shown beside the field it came from
 * (`LLM-S06`, `IDN-S05`); and that the call record draws the six facts of `LLM-R24` — and never the
 * payload or the narration (`LLM-S19`, `LLM-S20`).
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { settingsRoutes } from "../identity/routes";
import { callsTo, stubApi, type Reply } from "../../test/apiFake";
import { THE_VIEWER } from "../../test/dashboard";
import { NARRATION_OFF, NARRATION_ON, NO_CALLS, THE_CALLS } from "../../test/narration";
import { mount } from "../../test/mount";

/** `LLM-R05`: one change to these settings, as the trail records it — the values are JSON scalars. */
const THE_CHANGES = {
  events: [
    {
      id: "a-1",
      at: "2026-11-15T14:41:00+00:00",
      kind: "narration_settings_changed",
      member: { id: "sam", display_name: "Sam Rivera" },
      details: {
        changes: [
          { setting: "enabled", from: false, to: true },
          { setting: "daily_limit", from: 20, to: 10 },
          { setting: "api_key", from: false, to: true },
          { setting: "base_url", from: "", to: "https://api.example.com/v1" },
        ],
      },
    },
  ],
  limit: 5,
  offset: 0,
  total: 1,
  has_more: false,
};

/** Every route the page reads, with whatever a test wants to say about one of them. */
function theApi(overrides: Record<string, Reply> = {}): Record<string, Reply> {
  return {
    "GET /me": { body: THE_VIEWER },
    "GET /narration/settings": { body: NARRATION_OFF },
    "GET /narration/calls": { body: NO_CALLS },
    "GET /audit": { body: THE_CHANGES },
    ...overrides,
  };
}

/** The page, mounted through the settings routes the application really uses. */
function openTheScreen(overrides: Record<string, Reply> = {}) {
  const calls = stubApi(theApi(overrides)).calls;
  const view = mount([settingsRoutes], { at: "/settings/narration" });
  return { calls, view };
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("Settings → AI summaries", () => {
  it("LLM-S01 a new install's page says narration is off, and nothing has been sent", async () => {
    const { calls } = openTheScreen();
    await screen.findByRole("heading", { name: "AI summaries" });

    // `LLM-R01`: the page says what is off rather than leaving a gap, and it says nothing has left.
    expect(screen.getByText(/AI summaries are off/)).toBeDefined();
    // The four settings of `LLM-R03` are on the page, with the daily limit a household starts with.
    expect(screen.getByLabelText("Service address")).toBeDefined();
    expect(screen.getByLabelText("Model")).toBeDefined();
    expect(screen.getByLabelText("Key")).toBeDefined();
    expect((screen.getByLabelText("Summaries a day") as HTMLInputElement).value).toBe("20");
    // `LLM-R04`: the switch is not the last step — the preview is, and it is what the page offers.
    expect(screen.getByRole("button", { name: "Review and turn on…" })).toBeDefined();
    // And nothing has been written by looking at the page.
    expect(callsTo(calls, "/narration/settings").filter((one) => one.method === "PATCH")).toHaveLength(0);
  });

  it("LLM-S02 a Member reads every setting, changes nothing, and is told why", async () => {
    const member = { ...THE_VIEWER, member: { ...THE_VIEWER.member, role: "MEMBER" } };
    const { calls } = openTheScreen({
      "GET /me": { body: member },
      "GET /narration/settings": { body: NARRATION_ON },
    });
    await screen.findByText("Only an Owner can change these.");

    // `LLM-R02`, `IDN-R50`: the refusal names the rule, and no control on the page could change one.
    expect(screen.queryByRole("button", { name: "Save" })).toBeNull();
    expect(screen.queryByLabelText("Service address")).toBeNull();
    expect(screen.queryByRole("button", { name: "Review and turn on…" })).toBeNull();
    // The settings themselves are readable, which `LLM-R03`'s read is for.
    expect(screen.getByText("https://api.example.com/v1")).toBeDefined();
    expect(screen.getByText("example-small")).toBeDefined();
    // `settings.html`: the key is not on a Member's page at all — not its value, and not whether one
    // is saved.
    expect(screen.getByText("Not shown to your role")).toBeDefined();
    expect(screen.queryByText("saved")).toBeNull();
    // And the call records are an Owner's to read (`LLM-R20`), so a Member's page does not ask.
    expect(callsTo(calls, "/narration/calls")).toHaveLength(0);
  });

  it("LLM-S05 a saved key is said to be saved, and no route ever draws its value", async () => {
    openTheScreen({ "GET /narration/settings": { body: NARRATION_ON } });
    await screen.findByText("AI summaries are on.");

    // `LLM-R05`, `LLM-R08`: what the page knows about the key is that one is stored.
    expect(screen.getByText(/A saved key shows as/)).toBeDefined();
    expect(screen.getByText("saved")).toBeDefined();
    // Nothing on the page holds the key: the field is a password box with no value in it.
    expect((screen.getByLabelText("Key") as HTMLInputElement).value).toBe("");
  });

  it("LLM-S06 a refused address is shown beside the field it came from, in the API's own words", async () => {
    const refusal = {
      status: 422,
      body: {
        error: {
          code: "base_url_not_allowed",
          field: "base_url",
          message:
            "A plain http address is accepted only on the household's own network, so no request was made.",
        },
      },
    };
    openTheScreen({
      "GET /narration/settings": { body: NARRATION_OFF },
      "PATCH /narration/settings": refusal,
    });
    await screen.findByRole("heading", { name: "AI summaries" });

    // `LLM-R07`: the address is typed, saved, and the refusal comes back with the field it is about.
    fireEvent.change(screen.getByLabelText("Service address"), {
      target: { value: "http://api.example.com/v1" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    expect(await screen.findByText(/accepted only on the household's own network/)).toBeDefined();
  });

  it("LLM-S19 the record draws the six facts of a call, and never what was sent or the summary", async () => {
    openTheScreen({
      "GET /narration/settings": { body: NARRATION_ON },
      "GET /narration/calls": { body: THE_CALLS },
    });
    await screen.findByRole("region", { name: "Recent requests" });
    const panel = screen.getByRole("region", { name: "Recent requests" });
    // The records are read when the page opens, so the panel is ready when its own read has answered.
    await within(panel).findAllByText("Sam Rivera");

    // `LLM-R24`, `LLM-S19`: the time, the member, the model, the token counts, the outcome and a
    // fingerprint of the body — every one of them, on the row it belongs to.
    const first = within(panel).getAllByRole("row")[1] as HTMLElement;
    expect(within(first).getByText("15 Nov 2026, 15:00")).toBeDefined();
    expect(within(first).getByText("Sam Rivera")).toBeDefined();
    expect(within(first).getByText("Owner")).toBeDefined();
    expect(within(first).getByText("example-small")).toBeDefined();
    // `LLM-R24`: the cell is the total and the two counts it is made of, in section 5.14's words.
    expect(within(first).getByText("1,284 · 1,100 in · 184 out")).toBeDefined();
    expect(within(first).getByText("Succeeded")).toBeDefined();
    expect(within(first).getByText(/9f2c1d84a6be7c0e/)).toBeDefined();

    // And neither the payload nor the narration is anywhere in the record: a row holds a fingerprint
    // of the body and never the body, which is what `LLM-R24` makes true.
    expect(panel.textContent).not.toContain("Groceries");
    expect(panel.textContent).not.toContain("November has cost");
    expect(panel.textContent).not.toContain("286.14");
    // `LLM-R24`: and the one line under the table says what a row keeps and what it never keeps.
    expect(within(panel).getByText(/A row keeps the time, who asked, the model/)).toBeDefined();
  });

  it("LLM-S20 a discarded call carries its reason, and a reuse leaves no row at all", async () => {
    openTheScreen({
      "GET /narration/settings": { body: NARRATION_ON },
      "GET /narration/calls": { body: THE_CALLS },
    });
    await screen.findByRole("region", { name: "Recent requests" });
    const panel = screen.getByRole("region", { name: "Recent requests" });
    await within(panel).findAllByText("Sam Rivera");

    // `LLM-R25`: a discard is a row marked DISCARDED with the reason a provider that invents figures
    // should be visible by.
    expect(within(panel).getByText("Discarded")).toBeDefined();
    expect(
      within(panel).getByText(/it named an amount that is not in the figures it was given/),
    ).toBeDefined();
    expect(within(panel).getAllByText("Failed")).toHaveLength(2);
    // And the reuse is not a row at all, which the panel says rather than leaving to be noticed.
    expect(within(panel).getByText(/returns the stored answer/)).toBeDefined();
    // Five calls in the window, and five rows: nothing was invented and none was dropped.
    expect(within(panel).getAllByRole("row")).toHaveLength(THE_CALLS.calls.length + 1);
    // A provider that reported no usage at all leaves the token cell empty rather than at nought.
    expect(within(panel).getAllByText("—").length).toBe(2);
  });

  it("LLM-R02 turning narration off is an ordinary change an Owner makes", async () => {
    const { calls } = openTheScreen({
      "GET /narration/settings": { body: NARRATION_ON },
      "PATCH /narration/settings": { body: NARRATION_OFF },
    });
    await screen.findByText("AI summaries are on.");

    fireEvent.click(screen.getByRole("button", { name: "Turn AI summaries off" }));

    await waitFor(() => {
      const written = callsTo(calls, "/narration/settings").filter(
        (one) => one.method === "PATCH",
      );
      expect(written).toHaveLength(1);
      expect(written[0]?.body).toEqual({ enabled: false });
    });
  });

  it("LLM-R05 the page says what a change leaves behind, with both of its values", async () => {
    openTheScreen({ "GET /narration/settings": { body: NARRATION_ON } });
    await screen.findByRole("heading", { name: "AI summaries" });

    // `LLM-R05`, `OPS-R34`: every change is one record, drawn as the setting and the two values it
    // moved between — the key's change says a key was saved and never what it is.
    const trail = await screen.findByRole("region", { name: "Recent changes" });
    await within(trail).findByText("Sam Rivera");
    // The four changes the record holds: the switch and the key each went off to on, the limit came
    // down from 20 to 10, and the address was empty before it was set.
    expect(within(trail).getAllByText("Off")).toHaveLength(2);
    expect(within(trail).getAllByText("On")).toHaveLength(2);
    expect(within(trail).getByText("AI summaries")).toBeDefined();
    expect(within(trail).getByText("Key")).toBeDefined();
    expect(within(trail).getByText("(empty)")).toBeDefined();
    expect(within(trail).getByText("https://api.example.com/v1")).toBeDefined();
    // And the key itself is nowhere in what the trail draws.
    expect(trail.textContent).not.toContain("sk-");
  });
});

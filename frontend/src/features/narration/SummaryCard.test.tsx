/**
 * The summary card: `LLM-R01`, `LLM-R17`, `LLM-R21` to `LLM-R23`, and the states of the approved
 * `states.html` that the card can end in.
 *
 * The card is a panel of the dashboard (`D33`), so every test here mounts the real dashboard and reads
 * the card as the region it is. What no capture can prove is what these do: that narration **off**
 * draws no card and asks for nothing at all (`LLM-R01`); that a summary is plain text labelled
 * *AI-generated summary* and every figure beside it is unchanged (`LLM-S16`); that the card names the
 * model and the time (`LLM-S17`); that a provider which did not answer, an answer that was discarded
 * and a daily limit reached are each contained in the card while the other seven panels keep drawing
 * (`LLM-R09`, `LLM-R19`, `LLM-R20`, `LLM-R10`, `LLM-S07`, `LLM-S15`, `LLM-S03`); and that a Viewer
 * asks for a summary of their own figures and gets one (`LLM-R23`, `LLM-S18`).
 */
import { fireEvent, screen, waitFor, within } from "@testing-library/react";

import { callsTo, stubApi, type Reply } from "../../test/apiFake";
import { THE_ACCOUNTS, THE_CONTROL, THE_VIEWER, theSevenPanels } from "../../test/dashboard";
import {
  NARRATION_OFF,
  NARRATION_ON,
  THE_DISCARDED,
  THE_NARRATION,
  THE_VIEWERS_NARRATION,
} from "../../test/narration";
import { mountScreen } from "../../test/mount";
import { DashboardScreen } from "../dashboard/DashboardScreen";

/** Every route the dashboard reads, with whatever a test wants to say about the narration. */
function theApi(overrides: Record<string, Reply> = {}): Record<string, Reply> {
  const routes: Record<string, Reply> = {
    "GET /dashboard/months": { body: THE_CONTROL },
    "GET /accounts": { body: THE_ACCOUNTS },
    "GET /me": { body: THE_VIEWER },
  };
  for (const [name, panel] of Object.entries(theSevenPanels())) {
    routes[`GET /dashboard/panels/${name}`] = { body: panel };
  }
  return { ...routes, ...overrides };
}

/** The one panel a heading names, found as a region rather than by its text. */
function thePanel(heading: string): HTMLElement {
  return screen.getByRole("region", { name: heading });
}

/** The card, once it has stopped loading: the region it is, with its own read answered. */
async function theCard(): Promise<HTMLElement> {
  const card = await screen.findByRole("region", { name: "AI-generated summary" });
  await waitFor(() => {
    expect(card.querySelector(".skeleton")).toBeNull();
  });
  return card;
}

/** The refusal the API answers a provider that did not answer with (`LLM-R09`, `LLM-R27`). */
const PROVIDER_SILENT = {
  status: 502,
  body: {
    error: {
      code: "narration_provider_unreachable",
      message: "The model provider did not answer: the deadline of 30 seconds passed.",
    },
  },
};

/** The refusal a household that has made its day's summaries is answered with (`LLM-R10`). */
const THE_LIMIT_REACHED = {
  status: 409,
  body: {
    error: {
      code: "daily_limit_reached",
      resets_at: "2026-11-16T05:00:00+00:00",
      message:
        "This household has made its 20 summaries for today. The limit resets at midnight — " +
        "16 Nov 2026, 00:00 — and an Owner can raise it in Settings → AI summaries.",
    },
  },
};

/** `LLM-R17`: this member has never asked for one, which is what the card's own button is for. */
const NO_NARRATION_YET = {
  status: 404,
  body: {
    error: { code: "no_narration_yet", message: "This member has not been given a summary yet." },
  },
};

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the summary card", () => {
  it("LLM-R01 narration off draws no card and asks for nothing at all", async () => {
    const calls = stubApi(theApi({ "GET /narration/settings": { body: NARRATION_OFF } })).calls;
    mountScreen(<DashboardScreen />, { route: "/", at: "/" });
    await screen.findByText("Groceries");

    // `LLM-R01`: no card, no skeleton, and no request to the narration's own route — the dashboard is
    // what it was before this feature existed, which is what a new install shows.
    expect(screen.queryByRole("region", { name: "AI-generated summary" })).toBeNull();
    expect(callsTo(calls, "/narration")).toHaveLength(0);
    expect(callsTo(calls, "/narration/settings")).toHaveLength(1);
  });

  it("LLM-R01 a settings read that failed draws no card either, and asks nothing", async () => {
    // A refusal is not evidence that narration is on, and a card drawn on one would be a claim about a
    // provider nobody asked: what a member sees is the dashboard, which is the same as off.
    const calls = stubApi(
      theApi({
        "GET /narration/settings": {
          status: 500,
          body: { error: { code: "internal_error", message: "the settings could not be read" } },
        },
      }),
    ).calls;
    mountScreen(<DashboardScreen />, { route: "/", at: "/" });
    await screen.findByText("Groceries");

    expect(screen.queryByRole("region", { name: "AI-generated summary" })).toBeNull();
    expect(callsTo(calls, "/narration")).toHaveLength(0);
  });

  it("LLM-S16 the summary is plain text labelled AI-generated summary, and no figure beside it moves", async () => {
    stubApi(
      theApi({
        "GET /narration/settings": { body: NARRATION_ON },
        "GET /narration": { body: THE_NARRATION },
      }),
    );
    mountScreen(<DashboardScreen />, { route: "/", at: "/" });
    const card = await theCard();

    // `LLM-R21`: the label is the panel's own heading, and the answer is drawn as the text it is.
    expect(within(card).getByRole("heading", { name: "AI-generated summary" })).toBeDefined();
    expect(within(card).getByText(/November has cost \$812\.47 so far/)).toBeDefined();
    // It is prose rather than a drawing: no table and no picture of its own.
    expect(within(card).queryByRole("table")).toBeNull();
    expect(within(card).queryByRole("img")).toBeNull();

    // And every figure it describes is exactly what it was: the three tiles, the chart, the balance,
    // the bills and the category rows (`LLM-R21` replaces none of them).
    expect(within(thePanel("Monthly Income")).getByText("$0.00")).toBeDefined();
    // `DSH-R09` as amended: the spending tile draws its money going out without a minus.
    expect(within(thePanel("Forecasted Spend")).getByText("$3,932.96")).toBeDefined();
    expect(within(thePanel("Cash Flow")).getByText("-$64.20 shortfall")).toBeDefined();
    expect(within(thePanel("Spends & Forecast")).getByText("$3,932.96")).toBeDefined();
    expect(within(thePanel("Running Balance")).getByRole("img")).toBeDefined();
    expect(within(thePanel("Upcoming Bills")).getByText("Broadband")).toBeDefined();
    expect(within(thePanel("Categorized Spending")).getByText("Groceries")).toBeDefined();
  });

  it("LLM-S17 the card names the model that made it and the time it was made", async () => {
    stubApi(
      theApi({
        "GET /narration/settings": { body: NARRATION_ON },
        "GET /narration": { body: THE_NARRATION },
      }),
    );
    mountScreen(<DashboardScreen />, { route: "/", at: "/" });
    const card = await theCard();

    // `LLM-R22`: 20:00 UTC is 15:00 in the household's own zone, and it is written there, in the
    // words the rest of the application writes an instant in (`SPD-R05`, `SPD-R06`).
    expect(within(card).getByText("Written by example-small, 15 Nov 2026, 15:00.")).toBeDefined();
  });

  it("LLM-S07 a provider that did not answer says so, and the other seven panels keep their figures", async () => {
    stubApi(
      theApi({
        "GET /narration/settings": { body: NARRATION_ON },
        "GET /narration": PROVIDER_SILENT,
      }),
    );
    mountScreen(<DashboardScreen />, { route: "/", at: "/" });
    const card = await theCard();

    // `LLM-R09`: the deadline and the one retry are the server's; what the card says is the words of
    // the approved `states.html`, and it offers to ask again.
    expect(within(card).getByText("Summary unavailable")).toBeDefined();
    expect(within(card).getByRole("button", { name: "Ask again" })).toBeDefined();
    // The card kept its place, and nothing beside it changed.
    expect(within(thePanel("Monthly Income")).getByText("$0.00")).toBeDefined();
    expect(within(thePanel("Cash Flow")).getByText("-$64.20 shortfall")).toBeDefined();
    expect(within(thePanel("Categorized Spending")).getByText("Groceries")).toBeDefined();
  });

  it("LLM-S15 a discarded answer is shown as discarded with its reason and no words of its own", async () => {
    stubApi(
      theApi({
        "GET /narration/settings": { body: NARRATION_ON },
        "GET /narration": { body: THE_DISCARDED },
      }),
    );
    mountScreen(<DashboardScreen />, { route: "/", at: "/" });
    const card = await theCard();

    expect(within(card).getByText("This summary was discarded")).toBeDefined();
    expect(
      within(card).getByText(/It mentioned an amount that isn’t on this page, so it wasn’t shown/),
    ).toBeDefined();
    // `LLM-R19`: the answer went whole, so no part of it is shown as though it were true.
    expect(card.textContent).not.toContain("November has cost");
  });

  it("LLM-S03 the daily limit reached names when the limit resets", async () => {
    const calls = stubApi(
      theApi({
        "GET /narration/settings": { body: NARRATION_ON },
        "GET /narration": NO_NARRATION_YET,
        "POST /narration": THE_LIMIT_REACHED,
      }),
    ).calls;
    mountScreen(<DashboardScreen />, { route: "/", at: "/" });
    const card = await theCard();

    // `LLM-R17`: a summary is asked for, and the card's own button is how.
    fireEvent.click(within(card).getByRole("button", { name: "Ask for a summary" }));

    // `LLM-R10`, `SPD-R05`: `states.html` draws the count as the title and the moment the limit lifts as
    // the body, rendered in the household's own zone rather than read out of the server's sentence.
    expect(await within(card).findByText("20 of 20 summaries made today")).toBeDefined();
    expect(within(card).getByText(/16 Nov 2026, 00:00/)).toBeDefined();
    expect(callsTo(calls, "/narration").filter((call) => call.method === "POST")).toHaveLength(1);
  });

  it("LLM-S18 a Viewer asks for a summary of their own figures and reads it", async () => {
    const viewer = { ...THE_VIEWER, member: { ...THE_VIEWER.member, role: "VIEWER" } };
    const calls = stubApi(
      theApi({
        "GET /me": { body: viewer },
        "GET /narration/settings": { body: NARRATION_ON },
        "GET /narration": NO_NARRATION_YET,
        "POST /narration": { body: THE_VIEWERS_NARRATION },
      }),
    ).calls;
    mountScreen(<DashboardScreen />, { route: "/", at: "/" });
    const card = await theCard();

    // `LLM-R23`: the same card and the same button an Owner has, and nothing on it changes a figure.
    fireEvent.click(within(card).getByRole("button", { name: "Ask for a summary" }));

    expect(await within(card).findByText(/November has cost \$148\.90 so far/)).toBeDefined();
    await waitFor(() => {
      expect(within(card).getByRole("button", { name: "Ask for a new summary" })).toBeDefined();
    });
    expect(callsTo(calls, "/narration").filter((call) => call.method === "POST")).toHaveLength(1);
    // And the figures it describes are still the household's own, drawn where they were.
    expect(within(thePanel("Categorized Spending")).getByText("Groceries")).toBeDefined();
  });
});

import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClientProvider } from "@tanstack/react-query";
import { RouterProvider, createMemoryRouter, type RouteObject } from "react-router";

import { AppShell } from "./AppShell";
import { NAV, screenRoute, shellRoutes } from "./routes";
import { THEME_STORAGE_KEY } from "./theme";
import { callsTo, stubApi } from "../test/apiFake";
import { THE_VIEWER } from "../test/dashboard";
import { A_VIEWER, THE_OWNER, theFinishedHousehold, theGuideApi } from "../test/guide";
import { guideIsHidden, hideGuide, showGuide } from "../features/getting-started/hiding";
import { testQueryClient } from "../test/mount";
import { theApi } from "../test/insights";
import { ApiError } from "../lib/api/client";

/**
 * The shell inside the providers the application renders it in.
 *
 * The query client is here because the screens these routes answer with read through it — a screen of
 * the money area or of the insights reaches the API, and without the provider it would throw rather
 * than draw — so the shell's own tests render the tree `App.tsx` renders rather than a narrower one.
 *
 * The shell is the header and the region a screen is drawn in; the icon rail of phase 0 is gone
 * (`docs/amendments/000-vision-shell-header-and-user-menu.md`), so these tests no longer read a rail
 * and instead read the header, the member's own menu (`./UserMenu`) and the responsive classes the
 * drawing in `docs/mocks/phase-11-shell-header/` stands on.
 */
function show(entries: string[], routes: RouteObject[] = shellRoutes): void {
  render(
    <QueryClientProvider client={testQueryClient()}>
      <RouterProvider router={createMemoryRouter(routes, { initialEntries: entries })} />
    </QueryClientProvider>,
  );
}

/** The shell with one trivial screen in it, and somewhere for a sign-out to land. */
function showTheShellAt(entry = "/"): void {
  show(
    [entry],
    [
      {
        path: "/",
        element: <AppShell />,
        children: [{ index: true, element: <span>The screen</span> }],
      },
      { path: "/sign-in", element: <span>The sign-in screen</span> },
    ],
  );
}

afterEach(() => {
  // The hiding is the browser's, and the guide's store is the module's: each test starts shown.
  showGuide();
  window.localStorage.clear();
  vi.unstubAllGlobals();
});

describe("the app shell", () => {
  it("shows every money destination in the header, and marks the one you are on", () => {
    show(["/"]);
    const header = screen.getByRole("navigation", { name: "Sections" });
    for (const destination of NAV) {
      const inHeader = within(header).getByRole("link", { name: destination.label });
      expect(inHeader.getAttribute("href")).toBe(destination.path);
    }
    expect(
      within(header).getByRole("link", { name: "Dashboard" }).getAttribute("aria-current"),
    ).toBe("page");
    expect(
      within(header).getByRole("link", { name: "Bills" }).getAttribute("aria-current"),
    ).toBeNull();
  });

  it("keeps the rail gone, so Settings is a member's menu entry and not a header destination", () => {
    // The change's whole point: one navigation, in the header. The rail's navigation ("Main sections")
    // is not in the tree at all, Settings is not one of the header's destinations, and the only thing
    // that offers it is the member's own menu (`docs/amendments/000-vision-shell-header-and-user-menu.md`).
    show(["/"]);
    expect(screen.queryByRole("navigation", { name: "Main sections" })).toBeNull();
    const header = screen.getByRole("navigation", { name: "Sections" });
    expect(within(header).queryByRole("link", { name: "Settings" })).toBeNull();
  });

  it("names the brand and the screen it is on, now that the last destination is built", () => {
    // Slice 8.6 built the dashboard, which was the last of the six destinations still answering with
    // the phase 0 placeholder here, and slice 9.8 built `/settings/household`, which was the last
    // route left holding it — so the placeholder is gone from the application altogether. The claim is
    // corrected rather than hidden (a phase 0 fact a later phase's landing makes false).
    show(["/"]);
    expect(screen.getByText("Spendle")).toBeTruthy();
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Dashboard");
    expect(screen.queryByText("This screen is not built yet")).toBeNull();
    // The destination is shown once — in the header, the rail being gone — and it is marked current.
    const header = screen.getByRole("navigation", { name: "Sections" });
    const shown = within(header).getAllByRole("link", { name: "Dashboard" });
    expect(shown).toHaveLength(1);
    expect(shown[0]?.getAttribute("aria-current")).toBe("page");
  });

  it("answers an unknown path with the not-found state and keeps the navigation", () => {
    show(["/nowhere"]);
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Page not found");
    expect(screen.getByRole("navigation", { name: "Sections" })).toBeTruthy();
  });

  it("keeps the shell working when a screen fails, and offers to try it again", async () => {
    function Broken(): never {
      throw new Error("this screen failed");
    }
    show(["/broken"], [
      {
        path: "/",
        element: <AppShell />,
        children: [screenRoute("broken", <Broken />)],
      },
    ]);
    await waitFor(() => {
      // A screen that broke is not the same thing as an API that could not be reached, and the words
      // say which one happened.
      expect(screen.getByRole("alert").textContent).toContain("This screen could not be shown");
    });
    expect(screen.getByRole("navigation", { name: "Sections" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Retry" })).toBeTruthy();
  });

  it("says so in words when the API could not be reached at all", async () => {
    function Unreachable(): never {
      throw new ApiError("The API could not be reached.", {
        kind: "unreachable",
        status: 0,
        code: "UNREACHABLE",
      });
    }
    show(["/unreachable"], [
      {
        path: "/",
        element: <AppShell />,
        children: [screenRoute("unreachable", <Unreachable />)],
      },
    ]);
    await waitFor(() => {
      expect(screen.getByRole("alert").textContent).toContain("could not reach its own API");
    });
  });

  it("shows the loading state while a screen is on its way", () => {
    function Waiting(): never {
      throw new Promise<void>(() => undefined);
    }
    show(["/waiting"], [
      {
        path: "/",
        element: <AppShell />,
        children: [screenRoute("waiting", <Waiting />)],
      },
    ]);
    expect(screen.getByText("Loading")).toBeTruthy();
  });

  it("lets a member overrule the device's theme, and remembers what they chose", async () => {
    show(["/"]);
    const toggle = screen.getByRole("button", { name: "Light theme" });
    expect(document.documentElement.getAttribute("data-theme")).toBe("dark");
    toggle.click();
    await waitFor(() => {
      expect(document.documentElement.getAttribute("data-theme")).toBe("light");
    });
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe("light");
    expect(screen.getByRole("button", { name: "Dark theme" })).toBeTruthy();
  });

  it("renders the shell once, with one main region", () => {
    show(["/"]);
    expect(screen.getAllByRole("main")).toHaveLength(1);
    expect(screen.getAllByRole("banner")).toHaveLength(1);
  });

  it("keeps a wide screen from setting the width of the page on a phone", () => {
    // The rule the phase 1 mocks established, kept through the rail's withdrawal: the grid's single
    // track is `minmax(0, 1fr)`, not a bare `1fr`, and the main region carries `min-w-0`. Without them
    // a member table's own minimum width sets the width of the column, and every phone capture of
    // `docs/mocks/phase-01-identity/` is clipped. jsdom cannot measure layout, so the two classes are
    // what there is to read.
    show(["/"]);
    const shell = screen.getAllByRole("main")[0]?.parentElement;
    expect(shell?.className).toContain("minmax(0,1fr)");
    expect(shell?.className).not.toMatch(/\[var\(--rail-width\)_1fr\]/);
    const main = screen.getAllByRole("main")[0];
    expect(main?.className).toContain("min-w-0");
  });

  it("answers the insights area's paths inside the shell, the rules path before a finding id", async () => {
    // The list's counts line links to `/insights/rules` (`INS-R28`), so that address has to answer with
    // the rules page rather than with the finding whose id would be the word `rules` — which is what
    // makes the order of the two sibling routes a fact rather than a comment. The path is read through
    // the application's own table, not through a screen's test mounting the screen itself.
    stubApi(theApi());
    show(["/insights/rules"]);

    expect(
      await screen.findByRole("heading", { level: 1, name: "What each rule looked at" }),
    ).toBeTruthy();
    expect(screen.getByRole("navigation", { name: "Sections" })).toBeTruthy();
  });

  it("NAV-S01 draws the six destinations in order, Accounts among them", () => {
    show(["/"]);
    const header = screen.getByRole("navigation", { name: "Sections" });
    expect(within(header).getAllByRole("link").map((link) => link.textContent)).toEqual([
      "Dashboard",
      "Accounts",
      "Transactions",
      "Bills",
      "Forecast",
      "Insights",
    ]);
    // The destination the member is on is marked by a shape as well as a colour (`NAV-R02`), and
    // Settings is not among the six: it is reached from the member's own menu (`IDN-R34`).
    expect(
      within(header).getByRole("link", { name: "Dashboard" }).getAttribute("aria-current"),
    ).toBe("page");
    expect(
      within(header).getByRole("link", { name: "Accounts" }).getAttribute("aria-current"),
    ).toBeNull();
    expect(within(header).queryByRole("link", { name: "Settings" })).toBeNull();
  });

  it("NAV-S02 keeps all six destinations reachable at a phone width", () => {
    show(["/"]);
    const header = screen.getByRole("banner");
    const nav = screen.getByRole("navigation", { name: "Sections" });
    // Below `lg` the header wraps rather than clipping or hiding a destination (`SPD-R34`), and the
    // destinations take a row of their own inside it.
    expect(header.className).toContain("flex-wrap");
    expect(nav.className).toContain("order-3");
    expect(nav.className).toContain("w-full");
    expect(nav.className).toContain("flex-wrap");
    // All six are in that one navigation, and none of them is hidden behind a second one.
    expect(within(nav).getAllByRole("link")).toHaveLength(6);
    for (const destination of NAV) {
      expect(
        within(nav).getByRole("link", { name: destination.label }).className,
      ).not.toContain("hidden");
    }
  });
});

/**
 * The member's own menu, which is where Settings and Sign out live now the rail is gone
 * (`docs/mocks/phase-11-shell-header/`, decision 1). What no capture can prove: that the button names
 * the member `/api/me` answered with (`SPD-R37`), that it invents no name while the read is in flight
 * (`SPD-R25`), that its two entries go where they say, that Sign out really ends the session and
 * returns the member to the sign-in screen (`IDN-R36`), and that the panel is dismissible.
 */
describe("the member's own menu", () => {
  it("names the member /api/me answered with, and opens to Settings and Sign out", async () => {
    stubApi({ "GET /me": { body: THE_VIEWER } });
    showTheShellAt();

    const account = await screen.findByRole("button", { name: "Sam Rivera" });
    expect(account.getAttribute("aria-expanded")).toBe("false");

    fireEvent.click(account);
    expect(account.getAttribute("aria-expanded")).toBe("true");
    expect(screen.getByRole("link", { name: "Settings" }).getAttribute("href")).toBe("/settings");
    expect(screen.getByRole("button", { name: "Sign out" })).toBeTruthy();
  });

  it("says no name it does not have, while /api/me has not answered", () => {
    // `SPD-R25`: what is not known is not invented. With no answer for `/api/me` the button names
    // itself "Your account" rather than guessing a member's name.
    showTheShellAt();
    expect(screen.getByRole("button", { name: "Your account" })).toBeTruthy();
  });

  it("closes on Escape and on a click outside it, so it is not a menu a member fights", async () => {
    stubApi({ "GET /me": { body: THE_VIEWER } });
    showTheShellAt();
    const account = await screen.findByRole("button", { name: "Sam Rivera" });

    fireEvent.click(account);
    expect(screen.getByRole("button", { name: "Sign out" })).toBeTruthy();
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("button", { name: "Sign out" })).toBeNull();

    fireEvent.click(account);
    expect(screen.getByRole("button", { name: "Sign out" })).toBeTruthy();
    fireEvent.mouseDown(document.body);
    expect(screen.queryByRole("button", { name: "Sign out" })).toBeNull();
  });

  it("GST-R11 carries a Getting started entry while a step is not done, and it opens the guide's page", async () => {
    stubApi({ "GET /me": { body: THE_VIEWER }, ...theGuideApi(THE_OWNER) });
    showTheShellAt();

    fireEvent.click(await screen.findByRole("button", { name: "Sam Rivera" }));
    const entry = await screen.findByRole("link", { name: "Getting started" });
    expect(entry.getAttribute("href")).toBe("/getting-started");
    // The menu's other two entries are untouched by the guide (`GST-R11`).
    expect(screen.getByRole("link", { name: "Settings" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Sign out" })).toBeTruthy();
  });

  it("GST-S07 drops the menu's Getting started entry once every step is done", async () => {
    stubApi({
      "GET /me": { body: THE_VIEWER },
      ...theGuideApi(THE_OWNER, theFinishedHousehold()),
    });
    showTheShellAt();

    fireEvent.click(await screen.findByRole("button", { name: "Sam Rivera" }));
    await screen.findByRole("button", { name: "Sign out" });
    await waitFor(() => {
      expect(screen.queryByRole("link", { name: "Getting started" })).toBeNull();
    });
  });

  it("GST-S05 draws no Getting started entry for a Viewer", async () => {
    stubApi({ "GET /me": { body: THE_VIEWER }, ...theGuideApi(A_VIEWER) });
    showTheShellAt();

    fireEvent.click(await screen.findByRole("button", { name: "Sam Rivera" }));
    await screen.findByRole("button", { name: "Sign out" });
    expect(screen.queryByRole("link", { name: "Getting started" })).toBeNull();
  });

  it("GST-S08 keeps the menu's entry while the guide is hidden, because it is the way back", async () => {
    stubApi({ "GET /me": { body: THE_VIEWER }, ...theGuideApi(THE_OWNER) });
    // As if the member had hidden the guide from the Dashboard's card a moment ago (`GST-R12`).
    hideGuide();
    showTheShellAt();

    fireEvent.click(await screen.findByRole("button", { name: "Sam Rivera" }));
    const entry = await screen.findByRole("link", { name: "Getting started" });
    expect(entry.getAttribute("href")).toBe("/getting-started");
    expect(guideIsHidden()).toBe(true);
  });

  it("ends the session and returns the member to the sign-in screen", async () => {
    const calls = stubApi({
      "GET /me": { body: THE_VIEWER },
      "POST /sign-out": { status: 204 },
    }).calls;
    showTheShellAt();

    fireEvent.click(await screen.findByRole("button", { name: "Sam Rivera" }));
    fireEvent.click(screen.getByRole("button", { name: "Sign out" }));

    expect(await screen.findByText("The sign-in screen")).toBeTruthy();
    expect(callsTo(calls, "/sign-out")).toHaveLength(1);
  });

  it("wraps the header to two rows on a phone, keeping every destination reachable", () => {
    // The rail used to carry navigation below `md`; with it gone the header does, by wrapping. jsdom
    // cannot measure layout, so the classes are what there is to read — the same way the phase 1 rule
    // above is read (`SPD-R34`, decision 6 of `docs/mocks/phase-11-shell-header/README.md`).
    show(["/"]);
    const header = screen.getByRole("banner");
    expect(header.className).toContain("flex-wrap");
    expect(header.className).toContain("min-h-[var(--header-height)]");

    // The wordmark is dropped at a phone width, where the mark alone is the brand.
    expect(screen.getByText("Spendle").className).toContain("hidden");

    // The destinations take a row of their own below `lg`, and wrap inside it if they must.
    const nav = screen.getByRole("navigation", { name: "Sections" });
    expect(nav.className).toContain("order-3");
    expect(nav.className).toContain("w-full");
    expect(nav.className).toContain("flex-wrap");
    for (const destination of NAV) {
      expect(within(nav).getByRole("link", { name: destination.label })).toBeTruthy();
    }
  });
});

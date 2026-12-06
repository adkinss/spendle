import { render, screen, waitFor, within } from "@testing-library/react";
import { QueryClientProvider } from "@tanstack/react-query";
import { RouterProvider, createMemoryRouter, type RouteObject } from "react-router";

import { AppShell } from "./AppShell";
import { NAV, screenRoute, shellRoutes } from "./routes";
import { THEME_STORAGE_KEY } from "./theme";
import { stubApi } from "../test/apiFake";
import { testQueryClient } from "../test/mount";
import { theApi } from "../test/insights";
import { ApiError } from "../lib/api/client";

/**
 * The shell inside the providers the application renders it in.
 *
 * The query client is here because the screens these routes answer with read through it — a screen of
 * the money area or of the insights reaches the API, and without the provider it would throw rather
 * than draw — so the shell's own tests render the tree `App.tsx` renders rather than a narrower one.
 */
function show(entries: string[], routes: RouteObject[] = shellRoutes): void {
  render(
    <QueryClientProvider client={testQueryClient()}>
      <RouterProvider router={createMemoryRouter(routes, { initialEntries: entries })} />
    </QueryClientProvider>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the app shell", () => {
  it("shows every destination in the header and in the rail, and marks the one you are on", () => {
    show(["/"]);
    const header = screen.getByRole("navigation", { name: "Sections" });
    const rail = screen.getByRole("navigation", { name: "Main sections" });
    for (const destination of NAV) {
      const inHeader = within(header).getByRole("link", { name: destination.label });
      expect(inHeader.getAttribute("href")).toBe(destination.path);
      expect(within(rail).getByRole("link", { name: destination.label })).toBeTruthy();
    }
    expect(within(rail).getByRole("link", { name: "Settings" })).toBeTruthy();
    expect(
      within(header)
        .getByRole("link", { name: "Dashboard" })
        .getAttribute("aria-current"),
    ).toBe("page");
    expect(
      within(header)
        .getByRole("link", { name: "Bills" })
        .getAttribute("aria-current"),
    ).toBeNull();
  });

  it("names the brand and the screen it is on, now that the last destination is built", () => {
    // Slice 8.6 built the dashboard, which was the last of the six destinations still answering with
    // the phase 0 placeholder here, and slice 9.8 built `/settings/household`, which was the last
    // route left holding it — so the placeholder is gone from the application altogether and the
    // component itself was removed with it (`app/states.tsx`). The claim is corrected rather than
    // hidden (a phase 0 fact a later phase's landing makes false): nothing anywhere answers with it
    // now, and this screen's panels need no answer to be named — the heading is the shell's to draw.
    show(["/"]);
    expect(screen.getByText("Spendle")).toBeTruthy();
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Dashboard");
    expect(screen.queryByText("This screen is not built yet")).toBeNull();
    // The destination is shown twice — in the header and in the rail — and both are marked current.
    const shown = screen.getAllByRole("link", { name: "Dashboard" });
    expect(shown.length).toBeGreaterThan(1);
    for (const link of shown) {
      expect(link.getAttribute("aria-current")).toBe("page");
    }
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
    // The rule the phase 1 mocks established: the grid's second track is `minmax(0, 1fr)`, not a bare
    // `1fr`, and the main region carries `min-w-0`. Without them a member table's own minimum width
    // sets the width of the column, and every phone capture of `docs/mocks/phase-01-identity/` is
    // clipped. jsdom cannot measure layout, so the two classes are what there is to read.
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
});

import { render, screen, waitFor, within } from "@testing-library/react";
import { RouterProvider, createMemoryRouter, type RouteObject } from "react-router";

import { AppShell } from "./AppShell";
import { NAV, screenRoute, shellRoutes } from "./routes";
import { THEME_STORAGE_KEY } from "./theme";
import { ApiError } from "../lib/api/client";

function show(entries: string[], routes: RouteObject[] = shellRoutes): void {
  render(<RouterProvider router={createMemoryRouter(routes, { initialEntries: entries })} />);
}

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

  it("names the brand and the screen, and says the screen is not built yet", () => {
    // Slice 7.5 built the Insights screen, so this test's placeholder is the last destination still to
    // come: a phase 0 fact that a later phase's landing makes false is corrected here, not hidden.
    show(["/"]);
    expect(screen.getByText("Spendle")).toBeTruthy();
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Dashboard");
    expect(screen.getByText("This screen is not built yet")).toBeTruthy();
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
});

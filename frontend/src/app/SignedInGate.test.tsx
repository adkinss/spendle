/**
 * The gate between the browser router and the shell (`IDN-R54` to `IDN-R58`).
 *
 * This is where "is the member signed in?" is decided, and the file is arranged around the thing
 * that is easy to get wrong: telling four answers apart. A `401` is a sign-out; a `409` is an instance
 * with no household; a `200` is a member; and *no answer at all* is none of those — it is a gap, and a
 * member must be carried through it rather than signed out of it.
 *
 * The screens here are stand-ins, because what is under test is which address the member is put on and
 * which screen is drawn, not what any screen draws. The sign-in and setup pages are reached by a real
 * redirect through a real router, so the address each one is on can be read off the tree.
 */
import { act, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { JSX } from "react";
import { Outlet, RouterProvider, createMemoryRouter, useLocation, type RouteObject } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "../lib/api/client";
import { onRequestFailed } from "../lib/auth/refusals";
import { stubApi } from "../test/apiFake";
import { THE_VIEWER } from "../test/dashboard";
import { testQueryClient } from "../test/mount";
import { RETRY_ATTEMPTS, RETRY_DELAYS_MS, SignedInGate } from "./SignedInGate";

/** The address the router is really on, so a redirect is read as one rather than inferred. */
function WhereAmI(): JSX.Element {
  const here = useLocation();
  return <span>{`at ${here.pathname}${here.search}`}</span>;
}

/** The shell, standing in for `AppShell`: what matters is that it is behind the gate. */
function TheShell(): JSX.Element {
  return (
    <div>
      <nav aria-label="Sections">the shell</nav>
      <main>
        <Outlet />
      </main>
    </div>
  );
}

/** Every destination is behind the gate; the pages before sign-in are not. */
function theRoutes(): RouteObject[] {
  return [
    {
      path: "/",
      element: (
        <SignedInGate>
          <TheShell />
        </SignedInGate>
      ),
      children: [
        { index: true, element: <span>the dashboard</span> },
        { path: "insights", element: <span>the insights page</span> },
      ],
    },
    {
      path: "/sign-in",
      element: (
        <>
          <span>the sign-in page</span>
          <WhereAmI />
        </>
      ),
    },
    {
      path: "/setup",
      element: (
        <>
          <span>the setup page</span>
          <WhereAmI />
        </>
      ),
    },
  ];
}

function show(
  entry: string,
  client: QueryClient = testQueryClient(),
): QueryClient {
  render(
    <QueryClientProvider client={client}>
      <RouterProvider router={createMemoryRouter(theRoutes(), { initialEntries: [entry] })} />
    </QueryClientProvider>,
  );
  return client;
}

/** A refusal of the shape the API sends, which is what every test below answers with. */
function aRefusal(status: number, code: string): ApiError {
  return new ApiError("refused", { kind: "refused", status, code });
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

describe("deciding whether a member is signed in", () => {
  it("IDN-S50 IDN-R54 shows the checking state, then the sign-in page with the page asked for remembered", async () => {
    stubApi({
      "GET /me": {
        status: 401,
        body: { error: { code: "session_expired", message: "This session has ended." } },
      },
    });
    show("/insights");

    // Before the answer arrives, the member is told what is being checked rather than shown nothing.
    expect(screen.getByText("Checking your sign-in")).toBeTruthy();

    expect(await screen.findByText("the sign-in page")).toBeTruthy();
    // The address is the sign-in page's, carrying the page that was asked for.
    expect(screen.getByText(/at \/sign-in\?next=%2Finsights/)).toBeTruthy();
    // And no screen of the shell was ever drawn.
    expect(screen.queryByRole("navigation", { name: "Sections" })).toBeNull();
  });

  it("IDN-S57 draws the shell and the page asked for when a member is signed in", async () => {
    stubApi({ "GET /me": { body: THE_VIEWER } });
    show("/insights");

    expect(await screen.findByText("the insights page")).toBeTruthy();
    expect(screen.getByRole("navigation", { name: "Sections" })).toBeTruthy();
    expect(screen.queryByText("the sign-in page")).toBeNull();
    expect(screen.queryByText("the setup page")).toBeNull();
  });

  it("IDN-S53 sends a request to setup, and not to sign-in, while there is no household", async () => {
    stubApi({
      "GET /me": {
        status: 409,
        body: { error: { code: "setup_required", message: "This instance has not been set up yet." } },
      },
    });
    show("/");

    expect(await screen.findByText("the setup page")).toBeTruthy();
    expect(screen.getByText(/at \/setup/)).toBeTruthy();
    expect(screen.queryByText("the sign-in page")).toBeNull();
  });

  it("IDN-S54 carries the member through a gap and on to the page they asked for", async () => {
    vi.useFakeTimers();
    // The timings are a rule (`IDN-R56`), so the attempts are read from the module rather than written
    // here twice: five attempts, and the delays the specification fixes.
    expect(RETRY_ATTEMPTS).toBe(5);
    expect(RETRY_DELAYS_MS).toEqual([1000, 2000, 4000, 8000, 15000]);

    let asked = 0;
    stubApi({
      "GET /me": () => {
        asked += 1;
        return asked <= 2
          ? { status: 502, body: { error: { code: "bad_gateway", message: "no" } } }
          : { body: THE_VIEWER };
      },
    });
    show("/insights");

    // The first attempt is not answered, so the page says what it is doing.
    await act(async () => {
      await vi.advanceTimersByTimeAsync(0);
    });
    expect(screen.getByText("Spendle is not answering yet")).toBeTruthy();
    expect(screen.getByText(/attempt 1 of 5/)).toBeTruthy();

    // The second is not answered either, and the page keeps trying on its own.
    await act(async () => {
      await vi.advanceTimersByTimeAsync(RETRY_DELAYS_MS[0]);
    });
    expect(screen.getByText(/attempt 2 of 5/)).toBeTruthy();

    // The API is back. The member carries on where they were, and is never asked to sign in.
    await act(async () => {
      await vi.advanceTimersByTimeAsync(RETRY_DELAYS_MS[1]);
    });
    expect(screen.getByText("the insights page")).toBeTruthy();
    expect(screen.queryByText("the sign-in page")).toBeNull();
    expect(asked).toBe(3);
  });

  it("IDN-S55 names the failure and offers to try again once the attempts are spent", async () => {
    vi.useFakeTimers();
    stubApi({ "GET /me": { status: 502, body: { error: { code: "bad_gateway", message: "no" } } } });
    show("/insights");

    await act(async () => {
      await vi.advanceTimersByTimeAsync(0);
    });
    expect(screen.getByText("Spendle is not answering yet")).toBeTruthy();

    for (const delay of RETRY_DELAYS_MS) {
      await act(async () => {
        await vi.advanceTimersByTimeAsync(delay);
      });
    }

    expect(screen.getByText("Spendle could not reach its own API")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Try again" })).toBeTruthy();
    // Still no way to sign in: nothing here knows that the member is signed out.
    expect(screen.queryByText("the sign-in page")).toBeNull();
    expect(screen.queryByRole("link", { name: /sign in/i })).toBeNull();
    expect(screen.queryByRole("button", { name: /sign in/i })).toBeNull();
  });

  it("IDN-S56 asks once more when a request is refused, and redirects only if that is refused too", async () => {
    let alive = true;
    stubApi({
      "GET /me": () =>
        alive
          ? { body: THE_VIEWER }
          : { status: 401, body: { error: { code: "session_expired", message: "ended" } } },
    });
    const client = show("/insights");
    expect(await screen.findByText("the insights page")).toBeTruthy();

    // A read elsewhere is refused 401 while the session is in fact alive: the viewer is asked again,
    // the answer is 200, and the member stays exactly where they are.
    onRequestFailed(aRefusal(401, "session_expired"), client);
    await act(async () => {});
    expect(screen.getByText("the insights page")).toBeTruthy();
    expect(screen.queryByText("the sign-in page")).toBeNull();

    // Now it really has ended, and the second ask is refused too.
    alive = false;
    onRequestFailed(aRefusal(401, "session_expired"), client);
    expect(await screen.findByText("the sign-in page")).toBeTruthy();
    expect(screen.getByText(/at \/sign-in\?next=%2Finsights/)).toBeTruthy();
  });
});


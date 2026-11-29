/**
 * A screen, mounted the way the application mounts it: the query client the app uses and the router
 * that decides the address, so a test drives a screen through its own route and its own fetching
 * rather than by calling it directly.
 */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { RouterProvider, createMemoryRouter, type RouteObject } from "react-router";
import type { JSX } from "react";

/** A client that never retries and never caches between tests, so a failure is a failure at once. */
export function testQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: 0 }, mutations: { retry: false } },
  });
}

export function mount(
  routes: RouteObject[],
  { at = "/" }: { at?: string } = {},
): ReturnType<typeof render> {
  return render(
    <QueryClientProvider client={testQueryClient()}>
      <RouterProvider router={createMemoryRouter(routes, { initialEntries: [at] })} />
    </QueryClientProvider>,
  );
}

/** One screen at one address, with no shell around it and whatever the route's own parameters are. */
export function mountScreen(
  element: JSX.Element,
  { at = "/", route = "/" }: { at?: string; route?: string } = {},
): ReturnType<typeof render> {
  return mount([{ path: route, element }], { at });
}

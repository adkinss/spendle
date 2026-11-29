import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { JSX } from "react";
import { createBrowserRouter, RouterProvider } from "react-router";

import { authRoutes } from "../features/identity/routes";
import { shellRoutes } from "./routes";

/**
 * The application: the route skeleton in a browser router, with the screens that are drawn outside
 * the shell — setup, sign-in and the two link pages — beside it. `main.tsx` mounts this, and the
 * provider every screen fetches through is here, because a screen is not the place to decide how the
 * application caches what it reads.
 */
const router = createBrowserRouter([...authRoutes, ...shellRoutes]);

export function App(): JSX.Element {
  return (
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  );
}

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      // A read that failed is not retried on its own: the screens say what happened and offer the way
      // to try again (`SPD-R27`), rather than appearing to hang while it retries.
      retry: false,
      staleTime: 15_000,
    },
  },
});

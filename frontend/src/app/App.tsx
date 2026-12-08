import { MutationCache, QueryCache, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { JSX } from "react";
import { createBrowserRouter, RouterProvider } from "react-router";

import { authRoutes } from "../features/identity/routes";
import { onRequestFailed } from "../lib/auth/refusals";
import { appRoutes } from "./routes";

/**
 * The application: the route skeleton in a browser router, with the screens that are drawn outside
 * the shell — setup, sign-in and the two link pages — beside it. `main.tsx` mounts this, and the
 * provider every screen fetches through is here, because a screen is not the place to decide how the
 * application caches what it reads.
 *
 * The shell is behind `SignedInGate` (`IDN-R54`), and the gate lives in `./routes` rather than here:
 * it is part of the route table, so no screen can be added to the shell without passing through it.
 */
const router = createBrowserRouter([...authRoutes, ...appRoutes]);

export function App(): JSX.Element {
  return (
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  );
}

/**
 * One handler for every read and write that failed (`IDN-R57`).
 *
 * A `401` from anywhere means the session that carried the request has ended, and it makes the gate ask
 * again — once — before anybody is sent to the sign-in page. Every other failure is left to the screen
 * that asked, because the screen is where it can be named with words that fit it (`SPD-R27`), and
 * because an API that did not answer has said nothing about who is signed in.
 */
function noteFailure(error: unknown, failedKey?: readonly unknown[]): void {
  onRequestFailed(error, queryClient, failedKey);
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
  queryCache: new QueryCache({
    onError: (error, query) => {
      noteFailure(error, query.queryKey);
    },
  }),
  mutationCache: new MutationCache({ onError: (error) => noteFailure(error) }),
});


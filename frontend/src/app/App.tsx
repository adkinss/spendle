import { createBrowserRouter, RouterProvider } from "react-router";
import type { JSX } from "react";

import { shellRoutes } from "./routes";

/**
 * The application: the route skeleton in a browser router. `main.tsx` mounts this; nothing else is
 * needed until a phase adds providers for the data it fetches.
 */
const router = createBrowserRouter(shellRoutes);

export function App(): JSX.Element {
  return <RouterProvider router={router} />;
}

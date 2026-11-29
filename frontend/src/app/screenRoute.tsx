/**
 * One screen inside the shell: its own element and its own error boundary.
 *
 * The boundary belongs to the screen and not to the shell, so a screen that fails shows the failure
 * where the screen was and the navigation keeps working (`SPD-R27`). A boundary on the shell itself
 * would replace the whole shell, which is the opposite of what the requirement asks for.
 *
 * It lives here rather than in `routes.tsx` so an area can build its own routes without importing
 * the file that gathers them — the identity area's settings screens do exactly that.
 */
import type { ReactNode } from "react";
import type { RouteObject } from "react-router";

import { RouteError } from "./states";

export function screenRoute(path: string, element: ReactNode, index = false): RouteObject {
  const screen = { element, errorElement: <RouteError /> };
  return index ? { index: true, ...screen } : { path, ...screen };
}

import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

import { resetDevice } from "./device";

// Every test starts on a page with no theme applied and a device that prefers dark, and leaves
// nothing behind for the next one.
resetDevice();

afterEach(() => {
  cleanup();
  resetDevice();
  window.localStorage.clear();
});

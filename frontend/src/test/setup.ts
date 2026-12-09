import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";
import type { TestContext } from "vitest";

import { resetDevice } from "./device";
import { specNumbersOnScreen } from "./visibleText";

// Every test starts on a page with no theme applied and a device that prefers dark, and leaves
// nothing behind for the next one.
resetDevice();

afterEach((context: TestContext) => {
  // Nothing a member reads names a rule or a scenario of this project
  // (docs/amendments/000-vision-plain-words-second-pass.md section 7), and the cheapest place to
  // hold that is here: the screen of every test is read as it is left, so a screen mounted by any
  // test is checked without a test per screen. A test that has already failed says what it was
  // checking -- this guard would only bury that -- and the body is tidied either way.
  const found = context.task.result?.state === "fail" ? [] : specNumbersOnScreen(document.body);
  cleanup();
  resetDevice();
  window.localStorage.clear();
  if (found.length > 0) {
    throw new Error(
      [
        "A screen names a rule or a scenario number, which nothing a member reads may do",
        "(docs/amendments/000-vision-plain-words-second-pass.md section 7):",
        ...found.map((one) => `  ${one.number} in ${one.where}: ...${one.around}...`),
      ].join("\n"),
    );
  }
});


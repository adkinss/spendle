/**
 * Settings, as the phase 9 mock sheet draws it: Export between Household and Connections, for every
 * member (question 2 of `docs/mocks/phase-09-operations/README.md`).
 *
 * The sub-navigation is a claim about what exists, so the two screens it names are mounted here
 * through the real route table rather than one at a time: `/settings/household` is the settings page
 * rather than a placeholder, and `/settings/export` is the export. Connections stays an Owner's item
 * (`SYN-R01`), so it is the one section a Member does not see — and Export is not, because `OPS-R27`
 * gives every member their own data.
 */
import { screen, waitFor, within } from "@testing-library/react";

import { settingsRoutes } from "../identity/routes";
import { stubApi } from "../../test/apiFake";
import { mount } from "../../test/mount";

const SETTINGS = {
  id: "h-1",
  name: "Rivera Household",
  currency: "USD",
  time_zone: "America/New_York",
  created_at: "2026-11-01T12:00:00+00:00",
  sync_hour: 6,
  backup_hour: 3,
  detailed_logging: false,
};
const SAM = {
  id: "m-1",
  login_name: "sam",
  display_name: "Sam Rivera",
  role: "OWNER",
  status: "ACTIVE",
  created_at: "2026-11-01T12:00:00+00:00",
};
const ALEX = { ...SAM, id: "m-2", login_name: "alex", display_name: "Alex Chen", role: "MEMBER" };

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the settings sub-navigation", () => {
  it("OPS-R27 draws Export for every member, and Household is the phase 9 settings page", async () => {
    for (const [who, expected] of [
      [
        SAM,
        [
          "Household",
          "Export",
          "Connections",
          "Narration",
          "Categories",
          "Members",
          "Profile & sessions",
          "Audit trail",
        ],
      ],
      [
        ALEX,
        [
          "Household",
          "Export",
          "Narration",
          "Categories",
          "Members",
          "Profile & sessions",
          "Audit trail",
        ],
      ],
    ] as const) {
      vi.unstubAllGlobals();
      stubApi({
        "GET /me": { body: { household: SETTINGS, member: who, time_zone: SETTINGS.time_zone } },
        "GET /household": { body: SETTINGS },
        "GET /audit": { body: { events: [], limit: 5, offset: 0, total: 0, has_more: false } },
      });
      const view = mount([settingsRoutes], { at: "/settings/household" });

      // The role arrives with `/me`, so the sub-navigation settles a moment after the first paint:
      // the test waits for the list the role is entitled to rather than for whatever is drawn first.
      const nav = await screen.findByRole("navigation", { name: "Settings sections" });
      await waitFor(() => {
        expect(within(nav).getAllByRole("link")).toHaveLength(expected.length);
      });
      expect(within(nav).getAllByRole("link").map((each) => each.textContent)).toEqual([
        ...expected,
      ]);
      await screen.findByRole("heading", { name: "Household settings" });
      view.unmount();
    }
  });
});

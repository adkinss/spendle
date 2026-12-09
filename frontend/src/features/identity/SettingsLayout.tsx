/**
 * Settings, and the screens inside it.
 *
 * The rail's settings entry opens more than one screen, so Settings carries a sub-navigation with
 * Household, Export, Connections, AI summaries, Categories, Members, Your profile and Activity log —
 * the order and the items the approved phase 3 mock sheet draws (its decision 1) down to Export, which
 * the phase 9 sheet puts between Household and Connections (question 2 of
 * `docs/mocks/phase-09-operations/README.md`) and which was added to the list where it belongs.
 * Household is first because it is the household's own screen rather than one about the people in it.
 * Connections is the one item an Owner alone has (`SYN-R01`, `SYN-R48`), and the section you are on is
 * marked by a bar as well as a colour (`SPD-R34`). Three of the items are named differently from the
 * screens they open in phases 1, 4 and 10: section 1 of the plain-words amendment renamed *Narration*
 * to **AI summaries**, *Profile & sessions* to **Your profile** and *Audit trail* to **Activity log**,
 * and the paths did not move, because a rename is a word rather than a route.
 */

import type { JSX } from "react";
import { Outlet } from "react-router";

import { SectionNav } from "../../components/ui/primitives";
import { useViewer } from "./useViewer";

export const SETTINGS_SECTIONS = [
  { path: "/settings/household", label: "Household" },
  // Question 2 of `docs/mocks/phase-09-operations/README.md`: Export sits between Household and
  // Connections because it is the one settings page a Viewer uses, and because a member looking for
  // their data should not have to open the household's settings to find it (`OPS-R27`).
  { path: "/settings/export", label: "Export" },
  { path: "/settings/connections", label: "Connections" },
  // Question 1 of `docs/mocks/phase-10-narration/README.md`: AI summaries sit after Connections,
  // because those are the two things this instance talks to outside the household and this is the
  // second of them (`LLM-R06`). Every member reads the page; only an Owner changes it (`LLM-R02`).
  { path: "/settings/narration", label: "AI summaries" },
  // Decision 1 of `docs/mocks/phase-04-categories/README.md`: a category is household configuration
  // every member reads (`CAT-R11`), and the rules that assign one hang under it as a second level.
  { path: "/settings/categories", label: "Categories" },
  { path: "/settings/members", label: "Members" },
  { path: "/settings/profile", label: "Your profile" },
  { path: "/settings/audit", label: "Activity log" },
] as const;

/**
 * What a Member and a Viewer see: the same items the phase 1 mock drew, and no Connections.
 *
 * `SYN-R01` makes every act on a connection an Owner's, and `SYN-R48` says the runs of one are an
 * Owner's to read — so the item is not drawn for a role that would be refused the moment they
 * opened it (decision 11 of the phase 3 mock sheet). What a Member still reads is the accounts and
 * transactions a connection brings in, which is the accounts area's own screen. Export stays on the
 * list: `OPS-R27` gives every member their own data.
 */

export const MEMBER_SETTINGS_SECTIONS = SETTINGS_SECTIONS.filter(
  (section) => section.label !== "Connections",
);

export function SettingsLayout(): JSX.Element {
  const viewer = useViewer();
  // The role is unknown until `/api/me` answers, and the four items every role has are what is
  // drawn until then: an item is never shown to a member who may not have it.
  const sections = viewer.data?.member.role === "OWNER" ? SETTINGS_SECTIONS : MEMBER_SETTINGS_SECTIONS;
  return (
    <div className="flex min-w-0 flex-col gap-6">
      <h1 className="m-0 text-2xl font-semibold">Settings</h1>
      <SectionNav label="Settings sections" sections={sections} />
      <div className="min-w-0">
        <Outlet />
      </div>
    </div>
  );
}

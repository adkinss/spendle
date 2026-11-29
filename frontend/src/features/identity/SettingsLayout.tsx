/**
 * Settings, and the four screens inside it.
 *
 * The rail's settings entry opens more than one screen, so Settings carries a sub-navigation with
 * Members, Profile & sessions, Audit trail, and Household — which phase 9 draws, and which is named
 * here so the sub-navigation is complete from the first screen (decision 1 of the approved mock
 * sheet). The section you are on is marked by a bar as well as a colour (`SPD-R34`).
 */
import type { JSX } from "react";
import { NavLink, Outlet } from "react-router";

export const SETTINGS_SECTIONS = [
  { path: "/settings/members", label: "Members" },
  { path: "/settings/profile", label: "Profile & sessions" },
  { path: "/settings/audit", label: "Audit trail" },
  { path: "/settings/household", label: "Household" },
] as const;

export function SettingsLayout(): JSX.Element {
  return (
    <div className="flex min-w-0 flex-col gap-6">
      <h1 className="m-0 text-2xl font-semibold">Settings</h1>
      <nav aria-label="Settings sections" className="flex flex-wrap gap-1">
        {SETTINGS_SECTIONS.map((section) => (
          <NavLink
            key={section.path}
            to={section.path}
            className={({ isActive }) =>
              `relative rounded-md px-3 py-2 text-sm ${
                isActive ? "bg-surface-high text-accent-text" : "text-text-muted hover:text-text"
              }`
            }
          >
            {section.label}
          </NavLink>
        ))}
      </nav>
      <div className="min-w-0">
        <Outlet />
      </div>
    </div>
  );
}

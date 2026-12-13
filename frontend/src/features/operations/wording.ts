/**
 * The words the operations screens say, in one place.
 *
 * Three things live here because more than one screen needs them. The hours of `OPS-R32`, named the
 * way the approved `household.html` names them. The names of the five settings, which the settings
 * page and the trail both read (`OPS-R34` draws a change as the setting it moved, and the trail
 * lists the same acts). And the export's file list, which is a claim about the archive rather than
 * about the page: the names and the sentences beside them are the ones `operations/domain/exporting.py`
 * puts in the ZIP, and `tests/unit/test_operations_ui.py` holds the two files to each other so a
 * rename in one cannot leave the page describing a file that is not there.
 */
import type { AuditRecordFacts } from "../../lib/api/identity";

/** `OPS-R32`: the hours of a day, as the page's two selects offer them. */
export const HOURS_OF_A_DAY: number[] = Array.from({ length: 24 }, (_unused, hour) => hour);

/** An hour as a member reads it: `06:00`, and midnight named rather than numbered. */
export function hourWords(hour: number): string {
  return hour === 0 ? "Midnight" : `${String(hour).padStart(2, "0")}:00`;
}

/** `OPS-R32`: what each of the five settings is called, as the trail and the form both name it. */
export const SETTING_WORDS: Record<string, string> = {
  name: "Household name",
  time_zone: "Time zone",
  sync_hour: "Daily sync hour",
  backup_hour: "Backup hour",
  detailed_logging: "Detailed logging",
};

/** One setting as a sentence names it, for a record that has to read as one (`OPS-R34`). */
export function settingWords(setting: string): string {
  const named = SETTING_WORDS[setting];
  if (named === undefined) {
    return setting;
  }
  return named === "Household name" ? "the household name" : `the ${named.toLowerCase()}`;
}

/** One of `OPS-R34`'s changes, as the trail and the settings page both draw it. */
export type SettingChange = { setting: string; from: string; to: string };

/** The changes a `settings_changed` record holds, in the order it holds them. */
export function settingChanges(event: AuditRecordFacts): SettingChange[] {
  const held = event.details.changes;
  if (!Array.isArray(held)) {
    return [];
  }
  return held.flatMap((one) => {
    const change = one as Partial<SettingChange>;
    return typeof change.setting === "string" &&
      typeof change.from === "string" &&
      typeof change.to === "string"
      ? [{ setting: change.setting, from: change.from, to: change.to }]
      : [];
  });
}

/** A value as the page draws it: the switch's own words, and everything else as it was stored. */
export function valueWords(value: string): string {
  if (value === "true" || value === "on") {
    return "On";
  }
  if (value === "false" || value === "off") {
    return "Off";
  }
  return value;
}

/** `OPS-R27` to `OPS-R30`: one file of an export, as the page lists it. */
export type ExportFile = { name: string; holds: string; ownerOnly: boolean };

/** The archive's files, in the order `operations/domain/exporting.py` writes them. */
export const EXPORT_FILES: ExportFile[] = [
  { name: "accounts.csv", holds: "your accounts", ownerOnly: false },
  { name: "balance-snapshots.csv", holds: "one balance per day", ownerOnly: false },
  { name: "transactions.csv", holds: "every transaction", ownerOnly: false },
  { name: "splits.csv", holds: "split parts", ownerOnly: false },
  { name: "transfer-links.csv", holds: "both sides of a transfer", ownerOnly: false },
  { name: "paid-through-links.csv", holds: "a purchase and what paid for it", ownerOnly: false },
  { name: "categories.csv", holds: "your categories", ownerOnly: false },
  { name: "rules.csv", holds: "the rules that assign categories", ownerOnly: false },
  { name: "tags.csv", holds: "your tags", ownerOnly: false },
  { name: "transaction-tags.csv", holds: "which transaction carries which tag", ownerOnly: false },
  { name: "bills.csv", holds: "your bills", ownerOnly: false },
  { name: "bill-occurrences.csv", holds: "due dates and payments", ownerOnly: false },
  { name: "price-history.csv", holds: "price changes", ownerOnly: false },
  { name: "README.txt", holds: "what every column means", ownerOnly: false },
  { name: "members.csv", holds: "your household's members", ownerOnly: true },
  { name: "settings.csv", holds: "the settings", ownerOnly: true },
  { name: "audit-trail.csv", holds: "your activity log", ownerOnly: true },
];

/** `OPS-R30`: what no export holds, whatever else it holds. Section 5.3 of the amendment's five. */
export const NEVER_IN_AN_EXPORT: string[] = [
  "Passwords",
  "Sign-in sessions",
  "Invite and reset links",
  "Your bank login",
  "The encryption key",
];

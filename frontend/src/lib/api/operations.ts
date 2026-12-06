/**
 * The operations area's calls, one function per route of `009-operations.md` that a screen uses.
 *
 * Three of them are the household's own settings (`OPS-R32` to `OPS-R35`): the read every member may
 * make, the preview `OPS-R33` puts before a time zone change, and the write only an active Owner may
 * make — which carries the confirmation as a flag, because the change is two steps rather than one.
 * The fourth is the export, and it is a **link** rather than a call (`exportZipHref`): the archive is
 * a file the browser saves, and `OPS-R27`'s route answers it with `Content-Disposition: attachment`
 * exactly as the transactions CSV does (`ACC-R55`). A page that fetched it would hold the household's
 * whole data in memory to hand it back to the browser it came from.
 */
import { apiRequest } from "./client";
import { csrfHeaders } from "./csrf";
import type { HouseholdFacts } from "./identity";

/** `OPS-R33`: one thing a display time zone change moves, as it is and as it would be. */
export type WhatMovesFacts = { label: string; now: string; then: string };

/** `OPS-R33`: the rows an Owner reads before confirming — and nothing that has been saved. */
export type TimeZoneChangeFacts = {
  from_zone: string;
  to_zone: string;
  moves: WhatMovesFacts[];
};

/**
 * `OPS-R32`, `OPS-R34`: what a submission carries.
 *
 * The five settings and the confirmation, and no currency: `IDN-R03` fixes it at USD, and a value a
 * request could send is a value something could accept.
 */
export type HouseholdSettingsSubmission = {
  name: string;
  time_zone: string;
  sync_hour: number;
  backup_hour: number;
  detailed_logging: boolean;
  /** `OPS-R33`: an Owner saying "yes, I have seen what moves". */
  confirm_time_zone_change: boolean;
};

/** `OPS-R35`: the five settings, answered to every member who is signed in. */
export const readHouseholdSettings = (): Promise<HouseholdFacts> => apiRequest("household");

/** `OPS-R33`, first step: what the change would move, read without writing anything. */
export const previewTimeZoneChange = (timeZone: string): Promise<TimeZoneChangeFacts> =>
  apiRequest(`household/time-zone-preview?time_zone=${encodeURIComponent(timeZone)}`);

/** `OPS-R32`, `OPS-R34`: an active Owner changes the settings, confirmed where it has to be. */
export const changeHouseholdSettings = (
  submission: HouseholdSettingsSubmission,
  token?: string | null,
): Promise<HouseholdFacts> =>
  apiRequest("household", {
    method: "PATCH",
    headers: { ...csrfHeaders(token), "content-type": "application/json" },
    body: JSON.stringify(submission),
  });

/** `OPS-R27`: the one export route, as the address a link points at. */
export function exportZipHref(): string {
  return "/api/export";
}

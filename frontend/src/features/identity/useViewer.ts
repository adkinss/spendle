/**
 * Who the page is signed in as (`IDN-R48`).
 *
 * The viewer identity is the household, the member, the role and the zone every instant on a screen
 * is shown in, so each settings screen reads it once rather than guessing a zone. A refusal here is
 * the API's own: a session that has ended answers `session_expired`, and the screen says so.
 */
import { useQuery } from "@tanstack/react-query";

import { readMe } from "../../lib/api/identity";
import { THE_VIEWER_KEY } from "../../lib/auth/refusals";

export function useViewer(): ReturnType<typeof useQuery<Awaited<ReturnType<typeof readMe>>>> {
  return useQuery({ queryKey: THE_VIEWER_KEY, queryFn: readMe });
}

/** The zone to show an instant in: the member's own, or the browser's until it is known. */
export function zoneOf(viewer: Awaited<ReturnType<typeof readMe>> | undefined): string {
  return viewer?.time_zone ?? Intl.DateTimeFormat().resolvedOptions().timeZone;
}

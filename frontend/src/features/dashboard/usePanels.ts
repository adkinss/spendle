/**
 * The dashboard's nine reads: the seven panels, the month control and the household's own names.
 *
 * One query per panel (`DSH-R05`, `DSH-S06`), keyed by the panel and the month, so a member choosing
 * another month refetches and nothing else does — and so one panel's failure is that panel's own. The
 * two panels that are about *now* whatever month is shown take no month at all (`DSH-R27`,
 * `BIL-R33`), which is why the key says `current` for them rather than the month on the screen.
 *
 * **The account names are read rather than carried.** A bill's account and an account a stopped
 * source left out cross as ids (`BIL-R10`, `DSH-R12`), because a name belongs to the accounts area —
 * so the screen reads the household's own accounts once and looks each id up. No figure comes from
 * that read; the one other thing it answers is whether the household has any account at all, which is
 * what `DSH-R21`'s "nothing to show yet" turns on.
 */
import { useQuery } from "@tanstack/react-query";

import { readAccounts } from "../../lib/api/accounts";
import { readMonthControl, readPanel, type PanelName } from "../../lib/api/dashboard";

/** `DSH-R01`, `DSH-R02`: the month the screen is showing and the thirteen months it offers. */
export function useMonthControl(month: string | null) {
  return useQuery({
    queryKey: ["dashboard", "months", month ?? "current"],
    queryFn: () => readMonthControl(month),
  });
}

/** `D17`, `DSH-R05`: one panel's figures, on its own route, failing and giving up on its own. */
export function usePanel(name: PanelName, month: string | null) {
  return useQuery({
    queryKey: ["dashboard", "panel", name, month ?? "current"],
    queryFn: () => readPanel(name, month),
  });
}

/** `BIL-R10`, `DSH-R12`, `DSH-R21`: the household's accounts, for the ids a panel was told about. */
export function useAccounts() {
  return useQuery({
    queryKey: ["accounts"],
    queryFn: () => readAccounts(),
  });
}

/**
 * `OPS-R34`: a settings change drawn as the two values it moved between.
 *
 * The requirement asks for the old value and the new one, and a sentence about a change is not the
 * same thing as the change — so the trail and the settings page draw the same chips, from one copy of
 * the markup. `settings_changed` is the one kind whose details are a list of movements rather than a
 * value (`identity/application/household_settings.py`), and both screens read them through
 * `wording.ts`'s `settingChanges`.
 */
import type { JSX } from "react";

import { SETTING_WORDS, valueWords, type SettingChange } from "./wording";

export function SettingChangeChips({ changes }: { changes: SettingChange[] }): JSX.Element | null {
  if (changes.length === 0) {
    return null;
  }
  return (
    <span className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1">
      {changes.map((change) => (
        <span
          key={`${change.setting}-${change.from}-${change.to}`}
          className="inline-flex flex-wrap items-center gap-2 rounded-md border border-line px-2 py-0.5 text-xs"
        >
          <span className="font-semibold">{SETTING_WORDS[change.setting] ?? change.setting}</span>
          <span className="text-text-muted line-through">{valueWords(change.from)}</span>
          <span aria-hidden="true">→</span>
          <span className="sr-only">changed to</span>
          <span className="font-semibold">{valueWords(change.to)}</span>
        </span>
      ))}
    </span>
  );
}

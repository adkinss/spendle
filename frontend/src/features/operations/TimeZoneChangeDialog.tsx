/**
 * `OPS-R33`: the second step of a time zone change, shown over the page it came from.
 *
 * The requirement says the change must be shown before it is saved and confirmed *separately from the
 * edit*, and this dialog is both halves of that: opening it asks the API what the change would move —
 * a read that writes nothing — and the button that follows is the confirmation, carrying
 * `confirm_time_zone_change`. Nothing is saved by picking a zone, so a dialog dismissed here leaves the
 * household exactly as it was.
 *
 * The rows are the API's rather than this screen's: `OPS-R33` names month boundaries, job times and the
 * days-remaining figures, and the server works each of them out in the household's own zone
 * (`SPD-R06`) and answers it as it is now and as it would be.
 */
import { useQuery } from "@tanstack/react-query";
import { useState, type JSX } from "react";

import { ApiError } from "../../lib/api/client";
import { previewTimeZoneChange } from "../../lib/api/operations";
import { Banner, Button, Note, inputClass } from "../../components/ui/primitives";
import { zoneNames } from "../../lib/zoneNames";
import { hourWords } from "./wording";

export function TimeZoneChangeDialog({
  current,
  onKeep,
  onConfirm,
  pending,
}: {
  current: string;
  onKeep: () => void;
  onConfirm: (zone: string) => void;
  pending: boolean;
}): JSX.Element {
  const [zone, setZone] = useState(current);
  const preview = useQuery({
    queryKey: ["time-zone-preview", zone],
    queryFn: () => previewTimeZoneChange(zone),
    // The zone already in force moves nothing, so no read is made until a different one is picked.
    enabled: zone !== current,
  });
  const refusal = preview.error instanceof ApiError ? preview.error.message : null;

  return (
    <div
      className="fixed inset-0 z-10 flex items-start justify-center overflow-auto bg-black/60 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="zone-dialog-title"
    >
      <div className="mt-8 w-full max-w-3xl rounded-lg border border-line bg-surface p-6">
        <h2 className="mt-0 mb-2 text-lg font-semibold" id="zone-dialog-title">
          Change the display time zone?
        </h2>
        <Note>
          Nothing has been saved yet. These are the things that move, each shown as it is now and as it
          would be.
        </Note>

        <div className="mt-4 flex flex-col gap-1">
          <label className="text-sm font-semibold" htmlFor="zone-dialog-zone">
            Change it to
          </label>
          <select
            className={inputClass()}
            id="zone-dialog-zone"
            value={zone}
            onChange={(event) => setZone(event.target.value)}
          >
            {zoneNames(current).map((each) => (
              <option key={each} value={each}>
                {each}
              </option>
            ))}
          </select>
        </div>

        {refusal === null ? null : <Banner title={refusal} tone="alert" />}

        {zone === current ? (
          <Note>
            The household is already on {current}. Pick another zone to see what it would move.
          </Note>
        ) : null}

        {(preview.data?.moves ?? []).length === 0 ? null : (
          <table className="mt-4 w-full border-collapse text-sm">
            <thead>
              <tr className="text-left text-text-muted">
                <th scope="col" className="border-b border-line p-2">
                  What moves
                </th>
                <th scope="col" className="border-b border-line p-2">
                  {`In ${current}`}
                </th>
                <th scope="col" className="border-b border-line p-2">
                  {`In ${zone}`}
                </th>
              </tr>
            </thead>
            <tbody>
              {(preview.data?.moves ?? []).map((move) => (
                <tr key={move.label}>
                  <td className="border-b border-line p-2">{move.label}</td>
                  <td className="border-b border-line p-2">{move.now}</td>
                  <td className="border-b border-line p-2 font-semibold">{move.then}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}

        <Banner title="What this does not do">
          It changes no stored instant and re-reads nothing from the bank. A date already stored keeps
          its moment in time and is displayed in the new zone, so a transaction posted within an hour of
          midnight may move to the day before or after in every list, month boundary and forecast that
          covers it. When this is confirmed, the hour the daily sync and the backup run is{" "}
          {hourWords(1)} of the household's own day, in the new zone.
        </Banner>

        <Note>
          Confirming writes one record to the audit trail naming you, the setting, {current} and {zone}.
        </Note>

        <div className="mt-4 flex flex-wrap gap-3">
          <Button variant="quiet" onClick={onKeep}>
            {`Keep ${current}`}
          </Button>
          <Button disabled={zone === current || pending} onClick={() => onConfirm(zone)}>
            {`Change to ${zone}`}
          </Button>
        </div>
      </div>
    </div>
  );
}

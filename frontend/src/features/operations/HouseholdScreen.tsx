/**
 * Settings → Household: the five settings of `OPS-R32`, who may change them, and the record a change
 * leaves (`OPS-R34`).
 *
 * The page is drawn the way the approved `docs/mocks/phase-09-operations/household.html` draws it, and
 * three things about it are rules rather than layout. **Every member reads all five settings**
 * (`OPS-R35`), so a Member or a Viewer gets the same values with no control on them and the refusal
 * beside them, said in the words the role rule is: changing household settings is an active Owner's
 * (`IDN-R11`), and the screen does not offer a control it knows would be refused. **The display time
 * zone is the one setting this page does not finish** (`OPS-R33`): the button beside it opens the
 * dialog that shows what the change would move, and the change is confirmed there. And **the currency
 * is a value rather than a field** (`IDN-R03`): USD is fixed for this version, and a value a request
 * could send is a value something could accept.
 *
 * The right-hand column is what an Owner needs to understand what they are changing: the trail's own
 * `settings_changed` acts, newest first, drawn as the old value and the new one, and where the backups
 * go. The trail panel reads the API's own kind rather than filtering every act in the browser, and it
 * asks for nothing at all when the role may not read the trail (`IDN-R53`).
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent, type JSX, type ReactNode } from "react";

import { ApiError } from "../../lib/api/client";
import { readAudit, type Role } from "../../lib/api/identity";
import {
  changeHouseholdSettings,
  readHouseholdSettings,
  type HouseholdSettingsSubmission,
} from "../../lib/api/operations";
import {
  Banner,
  Button,
  Field,
  Note,
  Pill,
  Section,
  inputClass,
} from "../../components/ui/primitives";
import { ROLE_WORDS, moment } from "../identity/wording";
import { useViewer } from "../identity/useViewer";
import { SettingChangeChips } from "./ChangeChips";
import { TimeZoneChangeDialog } from "./TimeZoneChangeDialog";
import { HOURS_OF_A_DAY, hourWords, settingChanges } from "./wording";

/** `OPS-R34`: how many of the household's own changes the panel beside the form shows. */
const CHANGES_SHOWN = 5;

/** The settings the form may move, which is every one of them except the zone's own two steps. */
type Draft = { name: string; sync_hour: number; backup_hour: number; detailed_logging: boolean };

export function HouseholdScreen(): JSX.Element {
  const client = useQueryClient();
  const viewer = useViewer();
  const settings = useQuery({ queryKey: ["household"], queryFn: readHouseholdSettings });
  const [draft, setDraft] = useState<Draft | null>(null);
  const [changingZone, setChangingZone] = useState(false);

  const isOwner =
    viewer.data?.member.role === "OWNER" && viewer.data?.member.status === "ACTIVE";
  const changes = useQuery({
    queryKey: ["audit", "settings_changed"],
    queryFn: () => readAudit({ kind: "settings_changed", limit: CHANGES_SHOWN, offset: 0 }),
    enabled: isOwner,
  });
  const save = useMutation({
    mutationFn: (submission: HouseholdSettingsSubmission) => changeHouseholdSettings(submission),
    onSuccess: () => {
      setDraft(null);
      setChangingZone(false);
      void client.invalidateQueries();
    },
  });

  const refusal = save.error instanceof ApiError ? save.error.message : null;
  const held = settings.data;

  if (settings.isPending) {
    return (
      <Section>
        <span className="sr-only">Loading the household settings</span>
        <div className="skeleton h-40" aria-hidden="true" />
      </Section>
    );
  }
  if (held === undefined) {
    return (
      <Banner title="The settings did not load" tone="alert">
        {settings.error instanceof ApiError
          ? settings.error.message
          : "The request failed before it answered. Nothing on this screen has changed."}{" "}
        <Button variant="quiet" onClick={() => void settings.refetch()}>
          Try again
        </Button>
      </Banner>
    );
  }

  // The zone is the one setting the form does not move, so it is read once here rather than narrowed
  // out of `held` inside the two callbacks below, where TypeScript cannot follow the check.
  const currentZone = held.time_zone;
  const shown = {
    name: draft?.name ?? held.name,
    sync_hour: draft?.sync_hour ?? held.sync_hour,
    backup_hour: draft?.backup_hour ?? held.backup_hour,
    detailed_logging: draft?.detailed_logging ?? held.detailed_logging,
  };

  function saveTheForm(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    save.mutate({
      name: shown.name,
      time_zone: currentZone,
      sync_hour: shown.sync_hour,
      backup_hour: shown.backup_hour,
      detailed_logging: shown.detailed_logging,
      // The zone is not this form's to move: `OPS-R33`'s dialog is, and it carries the confirmation.
      confirm_time_zone_change: false,
    });
  }


  function confirmZone(zone: string): void {
    save.mutate({
      name: shown.name,
      time_zone: zone,
      sync_hour: shown.sync_hour,
      backup_hour: shown.backup_hour,
      detailed_logging: shown.detailed_logging,
      confirm_time_zone_change: true,
    });
  }

  return (
    <div className="grid min-w-0 gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
      <div className="flex min-w-0 flex-col gap-6">
        <h2 className="m-0 text-lg font-semibold">Household settings</h2>
        {refusal === null ? null : <Banner title={refusal} tone="alert" />}
        {save.isSuccess && draft === null ? (
          <Banner title="The settings have been saved">
            Every change is one record in the audit trail.
          </Banner>
        ) : null}

        <Section className="flex flex-col gap-6">
          <Note>
            Five settings, and the whole of what may be changed about this instance. The currency is
            fixed at USD for this version and is not a field.
          </Note>

          {isOwner ? (
            <form className="flex flex-col gap-6" onSubmit={saveTheForm}>
              <Field label="Name" htmlFor="setting-name">
                <input
                  className={inputClass()}
                  id="setting-name"
                  type="text"
                  value={shown.name}
                  onChange={(event) =>
                    setDraft((was) => ({ ...(was ?? shown), name: event.target.value }))
                  }
                />
              </Field>

              <Field
                label="Time zone"
                htmlFor="setting-zone"
                hint="Every date a member reads, every month boundary and every job time is this zone's."
              >
                <span className="text-base" id="setting-zone">
                  {currentZone}
                </span>
                <div className="mt-2">
                  <Button variant="quiet" onClick={() => setChangingZone(true)}>
                    Change time zone…
                  </Button>
                </div>
              </Field>
              <Field
                label="Daily sync hour"
                htmlFor="setting-sync"
                hint="The hour of the household's own day the bank connection is read. A day whose hour has passed is caught up once."
              >
                <select
                  className={inputClass()}
                  id="setting-sync"
                  value={String(shown.sync_hour)}
                  onChange={(event) =>
                    setDraft((was) => ({
                      ...(was ?? shown),
                      sync_hour: Number(event.target.value),
                    }))
                  }
                >
                  {HOURS_OF_A_DAY.map((hour) => (
                    <option key={hour} value={hour}>
                      {hourWords(hour)}
                    </option>
                  ))}
                </select>
              </Field>

              <Field
                label="Backup hour"
                htmlFor="setting-backup"
                hint="The hour the daily backup runs, in the same zone. The last fourteen are kept."
              >
                <select
                  className={inputClass()}
                  id="setting-backup"
                  value={String(shown.backup_hour)}
                  onChange={(event) =>
                    setDraft((was) => ({
                      ...(was ?? shown),
                      backup_hour: Number(event.target.value),
                    }))
                  }
                >
                  {HOURS_OF_A_DAY.map((hour) => (
                    <option key={hour} value={hour}>
                      {hourWords(hour)}
                    </option>
                  ))}
                </select>
              </Field>

              <Field label="Detailed logging" htmlFor="setting-detail">
                <span className="flex items-center gap-3">
                  <input
                    checked={shown.detailed_logging}
                    id="setting-detail"
                    role="switch"
                    type="checkbox"
                    onChange={(event) =>
                      setDraft((was) => ({
                        ...(was ?? shown),
                        detailed_logging: event.target.checked,
                      }))
                    }
                  />
                  <span className="text-sm">
                    {shown.detailed_logging
                      ? "On — the log carries the figures"
                      : "Off — normal level"}
                  </span>
                </span>
              </Field>

              <Field
                label="Currency"
                htmlFor="setting-currency"
                hint="Fixed at USD for this version. It is drawn here so nothing changes quietly."
              >
                <span className="flex items-center gap-3" id="setting-currency">
                  <span className="text-base">USD — US Dollar</span>
                  <Pill>Not changeable</Pill>
                </span>
              </Field>

              <div className="flex flex-wrap gap-3">
                <Button type="submit" disabled={save.isPending}>
                  Save changes
                </Button>
                <Button variant="quiet" onClick={() => setDraft(null)}>
                  Discard
                </Button>
              </div>
            </form>
          ) : (
            <>
              <ReadOnlySettings
                currency={held.currency}
                detailedLogging={shown.detailed_logging}
                name={shown.name}
                syncHour={shown.sync_hour}
                backupHour={shown.backup_hour}
                zone={currentZone}
              />
              <Banner title="Only an Owner changes these">
                {`Your role is ${roleWords(viewer.data?.member.role)}, and changing household settings is an Owner's. You can read every value on this page.`}
              </Banner>
            </>
          )}
        </Section>
      </div>

      {isOwner ? (
        <div className="flex min-w-0 flex-col gap-6">
          <Section className="min-w-0">
            <h3 className="mt-0 mb-2 text-base font-semibold">What a change leaves behind</h3>
            <Note>
              Every settings change is one record in the audit trail, naming the member, the setting,
              the old value and the new one.
            </Note>
            <ul className="mt-4 flex list-none flex-col gap-3 p-0 text-sm">
              {(changes.data?.events ?? []).map((event) => (
                <li className="rounded-md border border-line p-3" key={event.id}>
                  <span className="font-semibold">
                    {event.member?.display_name ?? "Spendle"}
                  </span>
                  <span className="text-text-muted">{` · ${moment(event.at, currentZone)}`}</span>
                  <SettingChangeChips changes={settingChanges(event)} />
                </li>
              ))}
              {(changes.data?.events ?? []).length === 0 ? (
                <li className="text-text-muted">No setting has been changed yet.</li>
              ) : null}
            </ul>
          </Section>

          <Section className="min-w-0">
            <h3 className="mt-0 mb-2 text-base font-semibold">Where the backups go</h3>
            <Note>
              The daily backup writes a dump and a manifest to the host directory the instance is
              configured with, at the backup hour, keeping the last fourteen. The dump holds the bank
              credential only as the cipher text Spendle wrote:{" "}
              <strong>the encryption key is not in it</strong>, so keep that key with the instance's
              other secrets rather than with the backups it opens — losing it costs the connection
              rather than the data, and the connection is re-attached with a fresh setup token.
            </Note>
            <Note>
              A backup is taken by the command `docs/operations.md` documents and by the daily job; the
              run and its outcome are read from the job's own record and the worker's log.
            </Note>
          </Section>
        </div>
      ) : null}

      {changingZone && isOwner ? (
        <TimeZoneChangeDialog
          current={currentZone}
          pending={save.isPending}
          onConfirm={confirmZone}
          onKeep={() => setChangingZone(false)}
        />
      ) : null}
    </div>
  );
}

/** A role as the refusal names it, which is the same word the members screen uses (`SPD-R10`). */
function roleWords(role: Role | undefined): string {
  return role === undefined ? "member" : ROLE_WORDS[role];
}

/** One setting of the read-only list: its name, and its value as text. */
function ReadOnlySetting({ name, value }: { name: string; value: ReactNode }): JSX.Element {
  return (
    <div className="flex flex-wrap items-baseline justify-between gap-3">
      <dt className="text-sm font-semibold">{name}</dt>
      <dd className="m-0">{value}</dd>
    </div>
  );
}

/**
 * `OPS-R35`: the same settings a member of any role reads, with nothing on them to change.
 *
 * It is deliberately not a form with `disabled` controls: a control that cannot be used invites the
 * question "why not?", and the refusal beside this list answers it in words.
 */
function ReadOnlySettings({
  name,
  zone,
  syncHour,
  backupHour,
  detailedLogging,
  currency,
}: {
  name: string;
  zone: string;
  syncHour: number;
  backupHour: number;
  detailedLogging: boolean;
  currency: string;
}): JSX.Element {
  return (
    <dl className="flex flex-col gap-4">
      <ReadOnlySetting name="Household name" value={name} />
      <ReadOnlySetting name="Display time zone" value={zone} />
      <ReadOnlySetting name="Daily sync hour" value={hourWords(syncHour)} />
      <ReadOnlySetting name="Backup hour" value={hourWords(backupHour)} />
      <ReadOnlySetting
        name="Detailed logging"
        value={<Pill>{detailedLogging ? "On" : "Off"}</Pill>}
      />
      <ReadOnlySetting name="Currency" value={`${currency} — US Dollar`} />
    </dl>
  );
}

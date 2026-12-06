/**
 * Settings → Narration: the four settings of `LLM-R03`, the switch, and the record each call leaves.
 *
 * The page is drawn the way the approved `docs/mocks/phase-10-narration/settings.html` draws it, and
 * four things about it are rules rather than layout.
 *
 * **Every member reads these settings; only an active Owner changes them** (`LLM-R02`, `LLM-R03`). A
 * Member or a Viewer gets the same values with no control on them and the refusal beside them, said in
 * the words the role rule is — and the key is not on their page at all, not its value and not whether
 * one is saved, which is what the folder's own page says.
 *
 * **The switch is not the way in** (`LLM-R04`). Narration is turned on by seeing the exact body that
 * would be sent and confirming it, so the page offers *Preview the payload…* rather than a control that
 * writes `enabled: true` on its own; the mock draws a switch there, and a switch that opened a dialog
 * instead of saving would be a control that does not do what it looks like it does. Turning narration
 * *off* is an ordinary change of a setting (`LLM-R02`) and is a button of its own.
 *
 * **Every change is a record** (`LLM-R05`), drawn on the right as the trail's own
 * `narration_settings_changed` acts — read by their kind rather than by filtering the whole trail in the
 * browser — with the key's change recorded and the key itself not.
 *
 * **And the call records are the panel below** (`LLM-R20`, `LLM-R24`), read only when the role may read
 * them: the route refuses a Member and a Viewer, so a page that asked anyway would show a refusal where
 * it should show nothing.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent, type JSX, type ReactNode } from "react";

import { ApiError } from "../../lib/api/client";
import { readAudit, type Role } from "../../lib/api/identity";
import {
  changeNarrationSettings,
  readNarrationSettings,
  type NarrationSettingsFacts,
  type NarrationSettingsSubmission,
} from "../../lib/api/narration";
import { Banner, Button, Field, Note, Pill, inputClass } from "../../components/ui/primitives";
import { ROLE_WORDS, moment } from "../identity/wording";
import { useViewer, zoneOf } from "../identity/useViewer";
import { CallRecordsPanel } from "./CallRecordsPanel";
import { PayloadPreviewDialog } from "./PayloadPreviewDialog";
import { NOTHING_SENT_BODY, NOTHING_SENT_TITLE, narrationChanges, settingWords } from "./wording";

/** `LLM-R05`: how many of the narration's own changes the panel beside the form shows. */
const CHANGES_SHOWN = 5;

/** What the form holds while it is being edited: the four settings, with the limit as it was typed. */
type Draft = { base_url: string; model: string; api_key: string; daily_limit: string };

/** One change of these settings, drawn as the setting it moved and both of its values. */
function NarrationChangeChips({
  changes,
}: {
  changes: ReturnType<typeof narrationChanges>;
}): JSX.Element | null {
  if (changes.length === 0) {
    return null;
  }
  return (
    <span className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1">
      {changes.map((change) => (
        <span
          className="inline-flex flex-wrap items-center gap-2 rounded-md border border-line px-2 py-0.5 text-xs"
          key={`${change.setting}-${change.from}-${change.to}`}
        >
          <span className="font-semibold">{settingWords(change.setting)}</span>
          <span className="text-text-muted line-through">{change.from}</span>
          <span aria-hidden="true">→</span>
          <span className="sr-only">changed to</span>
          <span className="font-semibold">{change.to}</span>
        </span>
      ))}
    </span>
  );
}

/** `LLM-R03`: one setting of the read-only list a Member and a Viewer read. */
function ReadOnlySetting({ name, value }: { name: string; value: ReactNode }): JSX.Element {
  return (
    <div className="flex flex-wrap items-baseline justify-between gap-3">
      <dt className="text-sm font-semibold">{name}</dt>
      <dd className="m-0">{value}</dd>
    </div>
  );
}

/** The refusal's own words beside the field it came from, where the API named one (`IDN-S05`). */
function theFieldError(refusal: ApiError | null, field: string): string | null {
  return refusal !== null && refusal.field === field ? refusal.message : null;
}

/** A role as the refusal names it, which is the same word the members screen uses (`SPD-R10`). */
function roleWords(role: Role | undefined): string {
  return role === undefined ? "member" : ROLE_WORDS[role];
}

export function NarrationScreen(): JSX.Element {
  const client = useQueryClient();
  const viewer = useViewer();
  const settings = useQuery({
    queryKey: ["narration", "settings"],
    queryFn: readNarrationSettings,
  });
  const [draft, setDraft] = useState<Draft | null>(null);
  const [previewing, setPreviewing] = useState(false);
  const isOwner = viewer.data?.member.role === "OWNER" && viewer.data?.member.status === "ACTIVE";
  const changes = useQuery({
    queryKey: ["audit", "narration_settings_changed"],
    queryFn: () => readAudit({ kind: "narration_settings_changed", limit: CHANGES_SHOWN, offset: 0 }),
    enabled: isOwner,
  });
  const save = useMutation({
    mutationFn: (submission: NarrationSettingsSubmission) => changeNarrationSettings(submission),
    onSuccess: () => {
      setDraft(null);
      void client.invalidateQueries();
    },
  });

  const zone = zoneOf(viewer.data);
  const held: NarrationSettingsFacts | undefined = settings.data;
  const refusal = save.error instanceof ApiError ? save.error : null;

  if (settings.isPending) {
    return (
      <section className="rounded-lg border border-line bg-surface p-6">
        <span className="sr-only">Loading the narration settings</span>
        <div className="skeleton h-40" aria-hidden="true" />
      </section>
    );
  }
  if (held === undefined) {
    return (
      <Banner title="The narration settings did not load" tone="alert">
        {settings.error instanceof ApiError
          ? settings.error.message
          : "The request failed before it answered. Nothing on this screen has changed."}
      </Banner>
    );
  }

  const shown = {
    base_url: draft?.base_url ?? held.base_url,
    model: draft?.model ?? held.model,
    api_key: draft?.api_key ?? "",
    daily_limit: draft?.daily_limit ?? String(held.daily_limit),
  };

  // The limit the household is on, read once here rather than narrowed out of `held` inside the
  // callback below, where TypeScript cannot follow the check — the same reading `HouseholdScreen` makes
  // of the time zone.
  const theLimit = held.daily_limit;

  function saveTheForm(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    const limit = Number(shown.daily_limit);
    save.mutate({
      base_url: shown.base_url,
      model: shown.model,
      daily_limit: Number.isFinite(limit) ? limit : theLimit,
      // `LLM-R05`: an empty key field means "leave the saved one alone", because a form can never show
      // the key it would be repeating.
      ...(shown.api_key === "" ? {} : { api_key: shown.api_key }),
    });
  }

  return (
    <div className="grid min-w-0 gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
      <div className="flex min-w-0 flex-col gap-6">
        <h2 className="m-0 text-lg font-semibold">Narration</h2>
        <Note>
          The optional written summary of a month, made by a language model the household points at.
          This is the only feature of Spendle that sends anything to a system the household does not
          own.
        </Note>

        {/* A refusal that is about a field is shown beside that field, and a refusal about the form as
            a whole is shown here — never the same sentence twice (`IDN-S05`). */}
        {refusal === null || refusal.field !== null ? null : (
          <Banner title={refusal.message} tone="alert" />
        )}
        {save.isSuccess && draft === null ? (
          <Banner title="The narration settings have been saved">
            Every change is one record in the audit trail, and the key is never in one.
          </Banner>
        ) : null}

        <section
          aria-labelledby="narration-settings-title"
          className="flex flex-col gap-6 rounded-lg border border-line bg-surface p-6"
        >
          <h3 className="m-0 text-base font-semibold" id="narration-settings-title">
            The settings
          </h3>

          {held.enabled ? (
            <Banner title="Narration is on">
              A summary is made only when a member asks for one, from that member's own figures.
              Nothing is sent on its own.
            </Banner>
          ) : (
            <Banner title={NOTHING_SENT_TITLE}>{NOTHING_SENT_BODY}</Banner>
          )}

          {isOwner ? (
            <form className="flex flex-col gap-6" onSubmit={saveTheForm}>
              <Field
                label="Address"
                htmlFor="narration-base-url"
                error={theFieldError(refusal, "base_url")}
              >
                <input
                  className={inputClass(theFieldError(refusal, "base_url") !== null)}
                  id="narration-base-url"
                  onChange={(event) =>
                    setDraft((was) => ({ ...(was ?? shown), base_url: event.target.value }))
                  }
                  placeholder="https://api.example.com/v1"
                  type="text"
                  value={shown.base_url}
                />
                <span className="text-xs text-text-muted">
                  Any service that answers an OpenAI-style chat completion at this address. An{" "}
                  <code>http://</code> address is accepted only for a loopback or private-network host,
                  so a local model works and a public one cannot be reached in the clear.
                </span>
              </Field>

              <Field label="Model" htmlFor="narration-model" error={theFieldError(refusal, "model")}>
                <input
                  className={inputClass(theFieldError(refusal, "model") !== null)}
                  id="narration-model"
                  onChange={(event) =>
                    setDraft((was) => ({ ...(was ?? shown), model: event.target.value }))
                  }
                  placeholder="example-small"
                  type="text"
                  value={shown.model}
                />
                <span className="text-xs text-text-muted">
                  The model to ask that service for, in the service's own words. It is shown on every
                  summary that model made, so a reader can judge how current it is.
                </span>
              </Field>

              <Field label="Key" htmlFor="narration-key" error={theFieldError(refusal, "api_key")}>
                <input
                  className={inputClass(theFieldError(refusal, "api_key") !== null)}
                  id="narration-key"
                  onChange={(event) =>
                    setDraft((was) => ({ ...(was ?? shown), api_key: event.target.value }))
                  }
                  placeholder={held.api_key_saved ? "a key is saved" : "not set"}
                  type="password"
                  value={shown.api_key}
                />
                <span className="text-xs text-text-muted">
                  {held.api_key_saved ? (
                    <>
                      A saved key is shown as <strong>saved</strong>:{" "}
                    </>
                  ) : (
                    "No key is saved. "
                  )}
                  its value is never sent back to a browser, and it is stored encrypted with this
                  instance's key.
                </span>
              </Field>

              <Field
                label="Narrations a day"
                htmlFor="narration-limit"
                error={theFieldError(refusal, "daily_limit")}
              >
                <input
                  className={inputClass(theFieldError(refusal, "daily_limit") !== null)}
                  id="narration-limit"
                  onChange={(event) =>
                    setDraft((was) => ({ ...(was ?? shown), daily_limit: event.target.value }))
                  }
                  type="text"
                  value={shown.daily_limit}
                />
                <span className="text-xs text-text-muted">
                  Counted on the server, in the household's own zone, and reset at midnight. 20 is what
                  a new household starts with.
                </span>
              </Field>

              <div className="flex flex-wrap gap-3">
                <Button disabled={save.isPending} type="submit">
                  Save changes
                </Button>
                <Button variant="quiet" onClick={() => setDraft(null)}>
                  Discard
                </Button>
              </div>
            </form>
          ) : (
            <>
              <dl className="flex flex-col gap-4">
                <ReadOnlySetting
                  name={settingWords("enabled")}
                  value={<Pill>{held.enabled ? "On" : "Off"}</Pill>}
                />
                <ReadOnlySetting
                  name={settingWords("base_url")}
                  value={held.base_url === "" ? "(empty)" : held.base_url}
                />
                <ReadOnlySetting
                  name={settingWords("model")}
                  value={held.model === "" ? "(empty)" : held.model}
                />
                <ReadOnlySetting name="API key" value="Not shown to your role" />
                <ReadOnlySetting name={settingWords("daily_limit")} value={String(held.daily_limit)} />
              </dl>
              <Banner title="Only an Owner changes narration">
                {`Your role is ${roleWords(viewer.data?.member.role)}. You can read these settings, and you can ask for a summary of your own figures — a Viewer can too. Changing a setting is an Owner's.`}
              </Banner>
            </>
          )}

          <div className="flex flex-wrap items-center gap-3">
            {held.enabled ? (
              <Button variant="quiet" onClick={() => save.mutate({ enabled: false })}>
                Turn narration off
              </Button>
            ) : isOwner ? (
              <Button onClick={() => setPreviewing(true)}>Preview the payload…</Button>
            ) : null}
            <span className="text-xs text-text-muted">
              {held.enabled
                ? "Turning it off stops every call at once; nothing already made is thrown away."
                : "Turning it on needs the payload preview seen and confirmed first."}
            </span>
          </div>
        </section>
      </div>

      {isOwner ? (
        <div className="flex min-w-0 flex-col gap-6">
          <section
            aria-labelledby="narration-changes-title"
            className="min-w-0 rounded-lg border border-line bg-surface p-6"
          >
            <h3 className="mt-0 mb-2 text-base font-semibold" id="narration-changes-title">
              What a change leaves behind
            </h3>
            <Note>
              Every change to these settings is one record in the audit trail, naming the member, the
              setting, the old value and the new one. The key's change is recorded and the key itself
              is not: what a record holds is that a key was saved, never what it is.
            </Note>
            <ul className="mt-4 flex list-none flex-col gap-3 p-0 text-sm">
              {(changes.data?.events ?? []).map((event) => (
                <li className="rounded-md border border-line p-3" key={event.id}>
                  <span className="font-semibold">{event.member?.display_name ?? "Spendle"}</span>
                  <span className="text-text-muted">{` · ${moment(event.at, zone)}`}</span>
                  <NarrationChangeChips changes={narrationChanges(event)} />
                </li>
              ))}
              {(changes.data?.events ?? []).length === 0 ? (
                <li className="text-text-muted">No narration setting has been changed yet.</li>
              ) : null}
            </ul>
          </section>

          <CallRecordsPanel zone={zone} />

          <p className="m-0 text-sm text-text-muted">
            Narration changes nothing else on the page: every figure, insight and forecast beside a
            summary is what it was, and a summary that fails takes nothing with it.
          </p>
        </div>
      ) : null}

      {previewing && isOwner ? (
        <PayloadPreviewDialog onDone={() => setPreviewing(false)} zone={zone} />
      ) : null}
    </div>
  );
}

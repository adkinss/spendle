/**
 * Settings → Audit trail: every act of the household, newest first (`IDN-R51` to `IDN-R53`), paged
 * and filtered by `OPS-R36`.
 *
 * The API answers a kind and its details, and the words a member reads are the screen's (`wording.ts`)
 * — which is what keeps an act's phrasing with the screen that renders it. The trail cannot be
 * changed or removed anywhere, so there is no control on the screen that could (`IDN-R52`); only an
 * active Owner may read it, so a Member or a Viewer sees the API's refusal (`IDN-R53`, `IDN-R50`).
 *
 * **The words are section 5.6 of the plain-words amendment's**, which is the approved `audit.html`
 * of phases 1 and 9: *Activity log* in place of *Audit trail*, the sentence under the heading, the
 * *Activity* and *Who* filters with *All activity* and *Everyone*, *Nothing matches these filters.*,
 * and a sentence for the AI summaries' own kind, which the screen drew as a raw code (defect 4).
 * The closing note went with them: the sentence the review approved is the one under the heading.
 *
 * Four filters, which are the four controls the approved `audit.html` draws: the kind of act, the
 * member behind it, and the two dates of its From and To fields. **The window is this screen's to
 * name**, because `OPS-R36` asks the read to page and no requirement sets a page size — so the page
 * size is a constant here rather than a number the route would have to invent. A date is the
 * household's own day (`SPD-R06`), and it travels as a date: the API reads it in the household's zone
 * rather than in UTC, which is what a person typing a date into a filter means by it.
 */
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useState, type FormEvent, type JSX } from "react";

import { ApiError } from "../../lib/api/client";
import { readAudit, readMembers } from "../../lib/api/identity";
import { Banner, Field, Pager, Panel, Button, controlBand, inputClass } from "../../components/ui/primitives";
import { SettingChangeChips } from "../operations/ChangeChips";
import { settingChanges } from "../operations/wording";
import { ACT_KINDS, actWords } from "./wording";
import { useViewer, zoneOf } from "./useViewer";

/** `OPS-R36`: how many records one page of the trail holds. No requirement sets one, so it is named. */
const PAGE_SIZE = 20;

/** The four filters, and what is in each of them at the moment. */
type Filters = { kind: string; member: string; from: string; to: string };

const NO_FILTERS: Filters = { kind: "", member: "", from: "", to: "" };

export function AuditScreen(): JSX.Element {
  const viewer = useViewer();
  const [filters, setFilters] = useState<Filters>(NO_FILTERS);
  const [page, setPage] = useState(1);
  const trail = useQuery({
    queryKey: ["audit", filters.kind, filters.member, filters.from, filters.to, page],
    // `ACC-R36`'s pattern (the transactions list): the page already read stays while the next one is
    // fetched, so narrowing the trail or turning a page does not blank the list and take the pager
    // with it.
    placeholderData: keepPreviousData,
    queryFn: () =>
      readAudit({
        kind: filters.kind,
        member: filters.member,
        since: filters.from,
        until: filters.to,
        limit: PAGE_SIZE,
        offset: (page - 1) * PAGE_SIZE,
      }),
  });
  const members = useQuery({ queryKey: ["members"], queryFn: readMembers });

  const refusal = trail.error instanceof ApiError ? trail.error.message : null;
  const zone = zoneOf(viewer.data);
  const events = trail.data?.events ?? [];
  const total = trail.data?.total ?? 0;

  /** Narrowing the trail asks a second question of the same screen, so it starts at its own first page. */
  function narrow(change: Partial<Filters>): void {
    setFilters((was) => ({ ...was, ...change }));
    setPage(1);
  }


  return (
    <div className="flex min-w-0 flex-col gap-6">
      <h2 className="m-0 text-lg font-semibold">Activity log</h2>
      <p className="m-0 text-sm text-text-muted">
        Everything that has happened in this household, newest first.
      </p>

      {refusal === null ? null : <Banner title={refusal} tone="alert" />}

      <Panel className="min-w-0">
        {/* The four filters stand while the list behind them is read again: narrowing the trail is
            asking a second question of the same screen, not leaving it. They are laid out from the
            top (`items-start`), not from the bottom, so From and To — whose hints stand under their
            dates — do not lift their own titles above Activity and Who; and the two buttons stand in
            the band a box is (`controlBand`), offset by a title's own line (`pt-6`), so they sit on
            the controls' line rather than under the hints. */}
        <form
          className="flex flex-wrap items-start gap-4"
          onSubmit={(event: FormEvent<HTMLFormElement>) => {
            event.preventDefault();
            setPage(1);
            void trail.refetch();
          }}
        >
          <Field label="Activity" htmlFor="audit-kind">
            <select
              className={inputClass()}
              id="audit-kind"
              value={filters.kind}
              onChange={(event) => narrow({ kind: event.target.value })}
            >
              <option value="">All activity</option>
              {ACT_KINDS.map((each) => (
                <option key={each.kind} value={each.kind}>
                  {each.words}
                </option>
              ))}
            </select>
          </Field>

          <Field label="Who" htmlFor="audit-member">
            <select
              className={inputClass()}
              id="audit-member"
              value={filters.member}
              onChange={(event) => narrow({ member: event.target.value })}
            >
              <option value="">Everyone</option>
              {(members.data?.members ?? []).map((each) => (
                <option key={each.id} value={each.id}>
                  {each.display_name} ({each.login_name})
                </option>
              ))}
            </select>
          </Field>

          <Field
            label="From"
            htmlFor="audit-from"
            hint="The household's own first day, and the whole of it."
          >
            <input
              className={inputClass()}
              id="audit-from"
              type="date"
              value={filters.from}
              onChange={(event) => narrow({ from: event.target.value })}
            />
          </Field>

          <Field label="To" htmlFor="audit-to" hint="The household's own last day, and the whole of it.">
            <input
              className={inputClass()}
              id="audit-to"
              type="date"
              value={filters.to}
              onChange={(event) => narrow({ to: event.target.value })}
            />
          </Field>

          <div className={`flex ${controlBand} flex-wrap items-center gap-2 pt-6`}>
            <Button variant="quiet" onClick={() => setFilters(NO_FILTERS)}>
              Clear
            </Button>
            <Button type="submit">Apply</Button>
          </div>
        </form>

        <ol className="mt-4 flex list-none flex-col gap-2 p-0">
          {trail.isPending ? (
            <li>
              <span className="sr-only">Loading the audit trail</span>
              <div className="skeleton h-40" aria-hidden="true" />
            </li>
          ) : null}
          {events.map((event) => (
            <li
              className="rounded-md border border-line p-3 text-sm"
              key={event.id}
              data-kind={event.kind}
            >
              <span>{actWords(event, zone)}</span>
              {/* `OPS-R34`: a settings change is drawn as the two values it moved between, which a
                  sentence is not — and `OPS-S27` reads the old value and the new one here. */}
              <SettingChangeChips changes={settingChanges(event)} />
            </li>
          ))}
          {events.length === 0 && !trail.isPending && refusal === null ? (
            <li className="text-sm text-text-muted">Nothing matches these filters.</li>
          ) : null}
        </ol>

        {/* `OPS-R36`: page through the trail rather than reading the whole of it at once. The words
            are the list's own (`ACC-R36`): both the page and the count over every page. */}
        {refusal !== null || total === 0 ? null : (
          <Pager
            number={page}
            pages={Math.ceil(total / PAGE_SIZE)}
            rows={events.length}
            totalCount={total}
            onPage={setPage}
          />
        )}
      </Panel>
    </div>
  );
}

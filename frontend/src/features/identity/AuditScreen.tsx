/**
 * Settings → Audit trail: every act of the household, newest first (`IDN-R51` to `IDN-R53`), paged
 * and filtered by `OPS-R36`.
 *
 * The API answers a kind and its details, and the words a member reads are the screen's (`wording.ts`)
 * — which is what keeps an act's phrasing with the screen that renders it. The trail cannot be
 * changed or removed anywhere, and the screen says so. Only an active Owner may read it, so a Member
 * or a Viewer sees the API's refusal naming the role that may not (`IDN-R53`, `IDN-R50`).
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
import { Banner, Field, Note, Pager, Panel, Button, inputClass } from "../../components/ui/primitives";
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
      <h2 className="m-0 text-lg font-semibold">Audit trail</h2>

      {refusal === null ? null : <Banner title={refusal} tone="alert" />}

      <Panel className="min-w-0">
        {/* The four filters stand while the list behind them is read again: narrowing the trail is
            asking a second question of the same screen, not leaving it. */}
        <form
          className="flex flex-wrap items-end gap-4"
          onSubmit={(event: FormEvent<HTMLFormElement>) => {
            event.preventDefault();
            setPage(1);
            void trail.refetch();
          }}
        >
          <Field label="Kind of act" htmlFor="audit-kind">
            <select
              className={inputClass()}
              id="audit-kind"
              value={filters.kind}
              onChange={(event) => narrow({ kind: event.target.value })}
            >
              <option value="">Every kind of act</option>
              {ACT_KINDS.map((each) => (
                <option key={each.kind} value={each.kind}>
                  {each.words}
                </option>
              ))}
            </select>
          </Field>

          <Field label="Member" htmlFor="audit-member">
            <select
              className={inputClass()}
              id="audit-member"
              value={filters.member}
              onChange={(event) => narrow({ member: event.target.value })}
            >
              <option value="">Every member</option>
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

          <div className="flex flex-wrap gap-2">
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
            <li className="text-sm text-text-muted">No act matches that.</li>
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

      <Note>
        The trail is newest first, and it cannot be changed or removed: the application has no route
        that adds, changes or deletes a record, and the API answers a kind and its details rather than
        a sentence, so the words you read are this screen's (`IDN-R52`). The four filters and the pager
        are the whole of what this page offers (`OPS-R36`), and only an active Owner sees it at all.
      </Note>
    </div>
  );
}

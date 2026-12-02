/**
 * Settings → Connections → Map accounts: what the bank reported, and what became of each account.
 *
 * `docs/mocks/phase-03-simplefin/map-accounts.html` is the reference, and its decisions are what
 * this file holds: the table takes the full width and every row states its outcome in a few words
 * (`SYN-R15`, `SYN-R16`, `SYN-R45`), a refusal is drawn in the row it refuses rather than in a
 * message at the top naming no account (`SYN-R17`), and the rules go under the table rather than
 * inside its cells.
 *
 * Only mapped accounts are synced (`SYN-R15`), and the three acts here are the whole of the
 * decision: map one to a new linked account, ignore it so nothing is created (`SYN-R16`), or unmap
 * it so it stops syncing and keeps everything it has (`SYN-R20`). A mapping makes a Spendle account,
 * so the form is the accounts area's own fields and its refusals are the accounts area's words —
 * which is why the names, types and visibilities are read from that area's `wording` rather than
 * written again here.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent, type JSX } from "react";
import { useParams } from "react-router";

import {
  type ReportedAccountFacts,
  ignoreReportedAccount,
  mapReportedAccount,
  readConnections,
  readReportedAccounts,
  unmapReportedAccount,
} from "../../lib/api/connections";
import { type AccountFacts, readAccounts } from "../../lib/api/accounts";
import { type MemberFacts, readMembers } from "../../lib/api/identity";
import { ApiError } from "../../lib/api/client";
import {
  Banner,
  Button,
  Field,
  Note,
  Placeholder,
  Section,
  Totals,
  TotalsItem,
  inputClass,
} from "../../components/ui/primitives";
import {
  TYPE_WORDS,
  typeWords,
  visibilityWords,
} from "../accounts/wording";
import { useViewer, zoneOf } from "../identity/useViewer";
import { momentOrNever } from "./wording";

/** The form's own fields, as a member typed them (`SYN-R15`). */
type Mapping = {
  name: string;
  type: string;
  visibility: string;
  owner_member_id: string;
};

const A_MAPPING: Mapping = {
  name: "",
  type: "CHECKING",
  visibility: "SHARED",
  owner_member_id: "",
};

/** The refusal a screen shows, in the API's own words (`SPD-R27`, `IDN-R50`). */
function refusalOf(error: unknown): string | null {
  return error instanceof ApiError ? error.message : null;
}

/** The sentence a refused act is shown in: the API's own, or a plain one if it was not an `ApiError`. */
function reasonOf(error: unknown): string {
  return refusalOf(error) ?? "The act could not be done.";
}

/**
 * What a reported account became, in a few words (`SYN-R15`, `SYN-R16`, `SYN-R45`).
 *
 * The mapped row names the Spendle account it feeds — its name, its type and who may see it, read
 * from the accounts area's own list rather than kept a second time here — and the two marks a row
 * can carry: that the source has stopped reporting it, and that only the first mapping of a shared
 * account syncs.
 */
function inSpendleWords(
  account: ReportedAccountFacts,
  linked: AccountFacts | undefined,
  connections: { id: string; name: string }[],
): string {
  if (account.duplicate_of_connection_id !== null) {
    const holder = connections.find((one) => one.id === account.duplicate_of_connection_id);
    return `Already mapped from ${holder?.name ?? account.duplicate_of_connection_id.slice(0, 8)}`;
  }
  if (account.state === "IGNORED") {
    return "Ignored · nothing created · can be mapped later";
  }
  if (account.state !== "MAPPED") {
    return "Not mapped · nothing stored";
  }
  const name = linked?.name ?? account.spendle_account_id?.slice(0, 8) ?? "a linked account";
  const what = [
    linked === undefined ? null : typeWords(linked.type),
    linked === undefined ? null : visibilityWords(linked.visibility),
  ]
    .filter((one): one is string => one !== null && one !== "")
    .join(" · ");
  const syncing = account.no_longer_reported ? "no longer reported" : "syncing";
  return `${name}${what === "" ? "" : ` · ${what}`} · ${syncing}`;
}

export function ReportedAccountsScreen(): JSX.Element {
  const { connectionId = "" } = useParams();
  const client = useQueryClient();
  const viewer = useViewer();
  const reported = useQuery({
    queryKey: ["reported-accounts", connectionId],
    queryFn: () => readReportedAccounts(connectionId),
  });
  const connections = useQuery({ queryKey: ["connections"], queryFn: readConnections });
  // `SYN-R15`: the account a mapping made is the accounts area's, so the row that says what an
  // account became reads it from that area's own list rather than keeping a second copy of it.
  const accounts = useQuery({ queryKey: ["accounts"], queryFn: () => readAccounts() });
  const members = useQuery({ queryKey: ["members"], queryFn: readMembers });
  const [mappingFor, setMappingFor] = useState<string | null>(null);
  const [held, setHeld] = useState<Mapping>(A_MAPPING);
  // `SYN-R17`: a refusal belongs to the row it refuses — the mock sheet's decision 5 — so what a
  // refused act is remembered with is the row's own id, and the sentence is drawn there.
  const [refusedRow, setRefusedRow] = useState<{
    id: string;
    message: string;
    field: string | null;
  } | null>(null);

  const refused = (id: string, error: unknown): void => {
    setRefusedRow({
      id,
      message: reasonOf(error),
      field: error instanceof ApiError ? error.field : null,
    });
  };
  const afterWriting = (): void => {
    setMappingFor(null);
    setHeld(A_MAPPING);
    setRefusedRow(null);
    void client.invalidateQueries();
  };
  const map = useMutation({
    mutationFn: (each: { reportedAccountId: string; submission: Mapping }) =>
      mapReportedAccount(connectionId, each.reportedAccountId, {
        name: each.submission.name,
        type: each.submission.type,
        visibility: each.submission.visibility,
        ...(each.submission.owner_member_id === ""
          ? {}
          : { owner_member_id: each.submission.owner_member_id }),
      }),
    onSuccess: afterWriting,
    onError: (error, sent) => refused(sent.reportedAccountId, error),
  });
  const ignore = useMutation({
    mutationFn: (reportedAccountId: string) =>
      ignoreReportedAccount(connectionId, reportedAccountId),
    onSuccess: afterWriting,
    onError: (error, sent) => refused(sent, error),
  });
  const unmap = useMutation({
    mutationFn: (reportedAccountId: string) =>
      unmapReportedAccount(connectionId, reportedAccountId),
    onSuccess: afterWriting,
    onError: (error, sent) => refused(sent, error),
  });
  const busy = map.isPending || ignore.isPending || unmap.isPending;

  if (reported.isPending) {
    return (
      <Section>
        <span className="sr-only">Loading what the bank reported</span>
        <div className="skeleton h-40" aria-hidden="true" />
      </Section>
    );
  }

  if (reported.error !== null && reported.error !== undefined) {
    return (
      <div className="flex flex-col gap-4">
        <h1 className="m-0 text-2xl font-semibold">Map accounts</h1>
        <Banner title="The reported accounts could not be read" tone="alert">
          {refusalOf(reported.error)}
        </Banner>
        <div>
          <Button onClick={() => void reported.refetch()}>Try again</Button>
        </div>
      </div>
    );
  }

  const view = reported.data;
  const rows = view?.accounts ?? [];
  const counts = view?.counts;
  const zone = zoneOf(viewer.data);
  const linked = accounts.data?.accounts ?? [];
  const owners: MemberFacts[] = members.data?.members ?? [];
  const named = (connections.data?.connections ?? []).map((one) => ({
    id: one.id,
    name: one.name,
  }));

  function submitMapping(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    if (mappingFor !== null) {
      map.mutate({ reportedAccountId: mappingFor, submission: held });
    }
  }

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        <h1 className="m-0 text-2xl font-semibold">Map accounts</h1>
        <p className="mt-1 text-sm text-text-muted">
          {`${view?.reported_by ?? "The bank"} reports ${counts?.reported ?? 0} accounts. Spendle
          tracks the ones you map, and it syncs nothing else.`}
        </p>
      </div>

      {/* A refusal is drawn in the row it refuses (the mock sheet's decision 5), so nothing here
          repeats it: the row says which account it was about, and this says nothing at all. */}

      <Section>
        <Totals>
          <TotalsItem
            label={`Reported by ${view?.reported_by ?? "the bank"}`}
            value={String(counts?.reported ?? 0)}
          />
          <TotalsItem label="Mapped" value={String(counts?.mapped ?? 0)} />
          <TotalsItem label="Ignored" value={String(counts?.ignored ?? 0)} />
          <TotalsItem label="Not tracked" value={String(counts?.not_tracked ?? 0)} />
          <TotalsItem
            label="Reported again by another connection"
            value={String(counts?.duplicates ?? 0)}
          />
        </Totals>
        <Note>
          {`Reported last on ${momentOrNever(view?.last_reported_at ?? null, zone)}. The source's own
          account id is kept with each row, because two banks may use the same name for different
          accounts (SYN-R14, SYN-R19).`}
        </Note>
      </Section>

      {rows.length === 0 ? (
        <Section>
          <Placeholder title="Nothing reported yet">
            <p>
              The bank answers with its account list on the first sync. Nothing is stored until you
              map an account, and an account you ignore creates nothing at all (SYN-R16).
            </p>
          </Placeholder>
        </Section>
      ) : null}



      {rows.length === 0 ? null : (
        <Section className="min-w-0">
          <h2 className="mt-0 mb-4 text-lg font-semibold">Reported accounts</h2>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[48rem] border-collapse text-sm">
              <thead>
                <tr className="text-left text-text-muted">
                  {["Reported account", "Reported by", "Currency", "In Spendle", "Actions"].map(
                    (heading) => (
                      <th scope="col" className="border-b border-line p-2" key={heading}>
                        {heading}
                      </th>
                    ),
                  )}
                </tr>
              </thead>
              <tbody>
                {rows.map((one) => (
                  <tr key={one.id}>
                    <td className="border-b border-line p-2">
                      <span className="block font-semibold">{one.name}</span>
                      <span className="block text-xs text-text-muted">
                        {`source id ${one.source_account_id}`}
                      </span>
                    </td>
                    <td className="border-b border-line p-2">{view?.reported_by ?? "—"}</td>
                    <td className="border-b border-line p-2">{one.currency}</td>
                    <td className="border-b border-line p-2">
                      {inSpendleWords(
                        one,
                        linked.find((account) => account.id === one.spendle_account_id),
                        named,
                      )}
                    </td>
                    <td className="border-b border-line p-2">
                      <span className="flex flex-wrap gap-2">
                        {one.state === "MAPPED" ? (
                          <Button variant="quiet" onClick={() => unmap.mutate(one.id)} disabled={busy}>
                            Unmap
                          </Button>
                        ) : (
                          <>
                            <Button
                              variant="quiet"
                              onClick={() => {
                                setRefusedRow(null);
                                setHeld({ ...A_MAPPING, name: one.name });
                                setMappingFor(one.id);
                              }}
                            >
                              Map
                            </Button>
                            {one.state === "IGNORED" ? null : (
                              <Button
                                variant="quiet"
                                onClick={() => ignore.mutate(one.id)}
                                disabled={busy}
                              >
                                Ignore
                              </Button>
                            )}
                          </>
                        )}
                        {/* `SYN-R17`, `SYN-R18`, `SYN-R19`: a refusal is drawn in the row it
                            refuses, in the API's own sentence, rather than at the top of the
                            table naming no account. */}
                        {refusedRow !== null && refusedRow.id === one.id && refusedRow.field === null ? (
                          <span className="text-sm text-alert" role="status">
                            {refusedRow.message}
                          </span>
                        ) : null}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Note>
            Only mapped accounts are synced (SYN-R15), and one reported account maps to exactly one
            Spendle account: mapping the same one twice is refused, and an account two connections
            share is a duplicate that only the first mapping syncs (SYN-R18, SYN-R19). A mapping can
            be removed at any time — unmapping stops the syncing and keeps the whole history
            (SYN-R20).
          </Note>
        </Section>
      )}
      {mappingFor === null ? null : (
        <Section>
          <h2 className="mt-0 mb-2 text-lg font-semibold">
            {`Map ${rows.find((one) => one.id === mappingFor)?.name ?? "this account"}`}
          </h2>
          <Note>
            Mapping creates one new linked account in Spendle and remembers the bank&apos;s own id
            for it. Its balance and transactions arrive with the next sync (`SYN-R15`).
          </Note>
          <form className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2" onSubmit={submitMapping}>
            <Field
              label="Name"
              htmlFor="mapping-name"
              hint="The bank calls it this, and the name is yours to change — it is a Spendle account like any other (ACC-R03)."
              error={
                refusedRow !== null &&
                refusedRow.id === mappingFor &&
                refusedRow.field === "name"
                  ? refusedRow.message
                  : null
              }
            >
              <input
                className={inputClass(
                  refusedRow !== null && refusedRow.id === mappingFor && refusedRow.field === "name",
                )}
                id="mapping-name"
                value={held.name}
                onChange={(event) => setHeld({ ...held, name: event.target.value })}
              />
            </Field>
            <Field
              label="Type"
              htmlFor="mapping-type"
              hint="The source reports a name and a currency and no type, so this starts at Checking and is yours to set (ACC-R02)."
            >
              <select
                className={inputClass()}
                id="mapping-type"
                value={held.type}
                onChange={(event) => setHeld({ ...held, type: event.target.value })}
              >
                {Object.entries(TYPE_WORDS).map(([value, words]) => (
                  <option key={value} value={value}>
                    {words}
                  </option>
                ))}
              </select>
            </Field>
            <Field label="Visibility" htmlFor="mapping-visibility">
              <select
                className={inputClass()}
                id="mapping-visibility"
                value={held.visibility}
                onChange={(event) => setHeld({ ...held, visibility: event.target.value })}
              >
                <option value="SHARED">Shared — every member of the household may see it</option>
                <option value="PRIVATE">Private — only you, and the members you grant</option>
              </select>
            </Field>
            <Field
              label="Owning member"
              htmlFor="mapping-owner"
              hint="The owner answers whose account this is; a Viewer's access is decided by the account's visibility (ACC-R04)."
            >
              <select
                className={inputClass()}
                id="mapping-owner"
                value={held.owner_member_id}
                onChange={(event) => setHeld({ ...held, owner_member_id: event.target.value })}
              >
                <option value="">{`You (${viewer.data?.member.display_name ?? "the acting Owner"})`}</option>
                {owners
                  .filter((one) => one.id !== viewer.data?.member.id)
                  .map((one) => (
                    <option key={one.id} value={one.id}>
                      {one.display_name}
                    </option>
                  ))}
              </select>
            </Field>
            <div className="flex items-end gap-3 md:col-span-2">
              <Button type="submit" disabled={busy}>
                Create the account
              </Button>
              <Button
                variant="quiet"
                onClick={() => {
                  if (mappingFor !== null) {
                    ignore.mutate(mappingFor);
                  }
                }}
                disabled={busy}
              >
                Ignore this account instead
              </Button>
            </div>
          </form>
        </Section>
      )}

    </div>
  );
}


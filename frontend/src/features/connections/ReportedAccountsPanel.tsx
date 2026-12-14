/**
 * Settings → Connections → one connection → **Edit**: the panel that chooses which of the accounts the
 * bank reported are tracked. `SYN-R57` puts it on Edit's page, under the title Edit draws.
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
 *
 * **Where this stands now.** The panel is Edit's own (`SYN-R57`, slice 21.6), so this file draws the
 * panel's body — its read, its counts, its table and its form — and the caller draws the panel's own
 * title above it, because a page's headings are the page's. It held a screen of its own until 21.7,
 * which is why the file was named `ReportedAccountsScreen.tsx`: that page is gone, and the address it
 * answered (`map-accounts`) now leads to Edit (`GST-R01` step 2, the amendment's section 5).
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
  Totals,
  TotalsItem,
  controlBand,
  inputClass,
} from "../../components/ui/primitives";
import {
  TYPE_WORDS,
  money,
  typeWords,
  visibilityWords,
} from "../accounts/wording";
import { useViewer, zoneOf } from "../identity/useViewer";
import { serviceAccountType, serviceSubject } from "./services";
import { UNMAP_WORDS, momentOrNever, theServicesTypeReason } from "./wording";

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
 * The mapped row names the Spendle account it feeds — its name, then how it stands: *synced*, who
 * may see it and whose it is, read from the accounts area's own list rather than kept a second time
 * here — and the two marks a row can carry: that the source has stopped reporting it, and that the
 * bank account two connections share is synced by the first of them.
 */
function inSpendleWords(
  account: ReportedAccountFacts,
  linked: AccountFacts | undefined,
  connections: { id: string; name: string }[],
  ownerName: (memberId: string) => string,
): string {
  if (account.duplicate_of_connection_id !== null) {
    const holder = connections.find((one) => one.id === account.duplicate_of_connection_id);
    return `Already synced from ${holder?.name ?? account.duplicate_of_connection_id.slice(0, 8)}`;
  }
  if (account.state === "IGNORED") {
    return "Ignored — you can add it later";
  }
  if (account.state !== "MAPPED") {
    return "Not added";
  }
  const name = linked?.name ?? account.spendle_account_id?.slice(0, 8) ?? "a linked account";
  const parts = [
    name,
    "synced",
    linked === undefined ? null : visibilityWords(linked.visibility).toLowerCase(),
    linked === undefined ? null : ownerName(linked.owner_member_id),
    account.no_longer_reported ? "no longer at the bank" : null,
  ];
  return parts.filter((one): one is string => one !== null && one !== "").join(" · ");
}

export function ReportedAccountsPanel(): JSX.Element {
  const { connectionId = "" } = useParams();
  const client = useQueryClient();
  const viewer = useViewer();
  const reported = useQuery({
    queryKey: ["reported-accounts", connectionId],
    queryFn: () => readReportedAccounts(connectionId),
  });
  const connections = useQuery({ queryKey: ["connections"], queryFn: readConnections });
  // `SYN-R16` as restated, `SYN-R58`: the word a mapped account's press carries is the way's — a
  // connection by sync is stopped, and a connection by file's imports are.
  const connection = (connections.data?.connections ?? []).find((one) => one.id === connectionId);
  const unmapWord = connection === undefined ? UNMAP_WORDS.SYNC : UNMAP_WORDS[connection.way];
  // `SYN-R15` as restated, `VNM-R02`, `PPL-R04`: for a connection whose one reported account is the
  // balance at its payment service, the type of the account is that service's own fact, so the form
  // draws the word and sends it. It is read the way the unmap word is: a list that has not answered
  // with the connection yet leaves the type the bank's own answer, which is the select.
  const theServicesType = connection === undefined ? null : serviceAccountType(connection.service);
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
      <div>
        <span className="sr-only">Loading what the bank reported</span>
        <div className="skeleton h-40" aria-hidden="true" />
      </div>
    );
  }

  if (reported.error !== null && reported.error !== undefined) {
    return (
      <div className="flex flex-col gap-4">
        {/* A failed read is one short banner (`docs/amendments/000-vision-plain-words-second-pass.md`
            section 2): the server's own sentence says nothing a member can act on. */}
        <Banner title="Couldn't load these accounts." tone="alert" />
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
  const ownerName = (memberId: string): string =>
    owners.find((one) => one.id === memberId)?.display_name ?? memberId.slice(0, 8);
  const linkedFor = (one: ReportedAccountFacts): AccountFacts | undefined =>
    linked.find((account) => account.id === one.spendle_account_id);
  // `SYN-R19`: the other connections that already sync an account this bank also reports, named in
  // the totals rather than in a sentence (`SYN-R14`).
  const alsoAt = [
    ...new Set(
      rows
        .map((one) => one.duplicate_of_connection_id)
        .filter((one): one is string => one !== null)
        .map((one) => named.find((each) => each.id === one)?.name ?? one.slice(0, 8)),
    ),
  ];

  function submitMapping(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    if (mappingFor !== null) {
      map.mutate({ reportedAccountId: mappingFor, submission: held });
    }
  }

  return (
    <div className="flex min-w-0 flex-col gap-4">
      <p className="m-0 text-sm text-text-muted">
        {`${view?.reported_by ?? "The bank"} reports ${String(counts?.reported ?? 0)} accounts.
          Spendle syncs only the accounts that you add here.`}
      </p>

      {/* A refusal is drawn in the row it refuses (the mock sheet's decision 5), so nothing here
          repeats it: the row says which account it was about, and this says nothing at all. */}

      <Totals>
        <TotalsItem label="Found" value={String(counts?.reported ?? 0)} />
        <TotalsItem label="Added" value={String(counts?.mapped ?? 0)} />
        <TotalsItem label="Ignored" value={String(counts?.ignored ?? 0)} />
        <TotalsItem label="Not added" value={String(counts?.not_tracked ?? 0)} />
        <TotalsItem
          label={alsoAt.length === 0 ? "Also at another connection" : `Also at ${alsoAt.join(", ")}`}
          value={String(counts?.duplicates ?? 0)}
        />
      </Totals>
      <Note>{`Last checked ${momentOrNever(view?.last_reported_at ?? null, zone)}.`}</Note>

      {rows.length === 0 ? (
        <Placeholder title="Nothing yet">
          <p>The bank sends its account list on the first sync.</p>
        </Placeholder>
      ) : (
        <div className="min-w-0">
          <h3 className="mt-0 mb-4 text-base font-semibold">Reported accounts</h3>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[48rem] border-collapse text-sm">
              <thead>
                <tr className="text-left text-text-muted">
                  {["Account", "Currency", "Balance", "In Spendle", "Actions"].map((heading) => (
                    <th scope="col" className="border-b border-line p-2" key={heading}>
                      {heading}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((one) => (
                  <tr key={one.id}>
                    <td className="border-b border-line p-2">
                      <span className="block font-semibold">{one.name}</span>
                    </td>
                    <td className="border-b border-line p-2">{one.currency}</td>
                    {/* `SYN-R14`: the balance is the Spendle account's own, and a row that has no
                        account yet has no balance to show — no reported balance is stored. */}
                    <td className="money border-b border-line p-2 text-right">
                      {linkedFor(one)?.balance === null || linkedFor(one)?.balance === undefined
                        ? "—"
                        : money(
                            linkedFor(one)?.balance?.minor_units ?? 0,
                            linkedFor(one)?.balance?.currency ?? one.currency,
                          )}
                    </td>
                    <td className="border-b border-line p-2">
                      {inSpendleWords(one, linkedFor(one), named, ownerName)}
                    </td>
                    <td className="border-b border-line p-2">
                      <span className="flex flex-wrap gap-2">
                        {one.state === "MAPPED" ? (
                          <Button variant="quiet" onClick={() => unmap.mutate(one.id)} disabled={busy}>
                            {unmapWord}
                          </Button>
                        ) : (
                          <>
                            <Button
                              variant="quiet"
                              onClick={() => {
                                setRefusedRow(null);
                                // `VNM-R02`, `PPL-R04`: the form opens holding the type its field
                                // draws — the service's own for a balance at a payment service, and
                                // the member's answer for a bank — so the mapping the act takes is
                                // the one the member read on the page.
                                setHeld({
                                  ...A_MAPPING,
                                  name: one.name,
                                  ...(theServicesType === null ? {} : { type: theServicesType }),
                                });
                                setMappingFor(one.id);
                              }}
                            >
                              Add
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
            Only the accounts you add are synced, and one bank account becomes exactly one Spendle
            account: adding the same one twice is refused, and an account two connections share is
            added by the first one only. You can stop syncing an account at any time, and its whole
            history stays.
          </Note>
        </div>
      )}
      {mappingFor === null ? null : (
        <div className="rounded-md border border-line-strong bg-surface-high p-4">
          <h3 className="mt-0 mb-2 text-base font-semibold">
            {`Add ${rows.find((one) => one.id === mappingFor)?.name ?? "this account"}`}
          </h3>
          <Note>
            It becomes a Spendle account, and its balance and transactions arrive at the next sync.
          </Note>
          <form className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2" onSubmit={submitMapping}>
            <Field
              label="Name"
              htmlFor="mapping-name"
              hint="The bank's name for it, and yours to change"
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
            {/* `SYN-R15`: the type is the member's answer for a bank — and the bank's answer is what a
                connection the list has not answered with yet gets, so both conditions draw the
                select. */}
            {theServicesType === null || connection === undefined ? (
              <Field
                label="Type"
                htmlFor="mapping-type"
                hint="The bank doesn't say which type this is"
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
            ) : (
              /* `SYN-R15` as restated, `VNM-R02`, `PPL-R04`: this service's account is one type, so
                 the field states the word and offers no other — a select would offer answers the API
                 refuses (the mock's decision 1). The reason stands under it as any hint does (the
                 mock's decision 2), and it is drawn as the mock draws it: the label, then the word on
                 the band a box stands on, then the hint — the shape the category and tag forms give a
                 field that is not a control. */
              <div className="flex flex-col gap-1">
                <span className="text-sm font-semibold">Type</span>
                <div className={`flex ${controlBand} items-center`}>
                  <span className="text-base font-semibold">{typeWords(theServicesType)}</span>
                </div>
                <span className="text-xs text-text-muted">
                  {theServicesTypeReason(serviceSubject(connection.service))}
                </span>
              </div>
            )}
            <Field label="Visibility" htmlFor="mapping-visibility">
              <select
                className={inputClass()}
                id="mapping-visibility"
                value={held.visibility}
                onChange={(event) => setHeld({ ...held, visibility: event.target.value })}
              >
                <option value="SHARED">Shared — everyone in the household</option>
                <option value="PRIVATE">Private — only you and the people you choose</option>
              </select>
            </Field>
            <Field
              label="Owning member"
              htmlFor="mapping-owner"
              hint="Who the account belongs to"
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
                Add account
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
                Ignore
              </Button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}


/**
 * One account: its balance, its recent rows, who may see it, and the two acts that end it.
 *
 * `ACC-R16` is the balance and its times. `ACC-R04`, `R09` and `R10` are the visibility panel: only
 * the owning member changes what an account's visibility is, and while it is private the members it
 * has been opened to are listed and can be taken off it — `ACC-R10` gives that to the owner or to an
 * Owner of the household. `ACC-R06` and `R08` are the archive and the delete, and a refusal is the
 * API's own sentence because only the API knows which rule stopped it (a row behind it, or a transfer
 * link).
 *
 * The panel of balance snapshots that `account.html` draws is **not** here: no route reads an
 * account's snapshots, and `ACC-R14` is a rule about which one counts rather than a requirement for a
 * list of them. Decision 3 of the mock sheet names exactly this as the alternative, so the screen
 * shows the balance in use with when it was taken and stops there. The slice's note has both this and
 * the missing unarchive.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type JSX } from "react";
import { Link, useNavigate, useParams } from "react-router";

import {
  type GrantFacts,
  type Visibility,
  archiveAccount,
  changeVisibility,
  deleteAccount,
  grantAccess,
  readAccount,
  readAccountTransactions,
  readGrants,
  revokeAccess,
} from "../../lib/api/accounts";
import { ApiError } from "../../lib/api/client";
import { readMembers } from "../../lib/api/identity";
import {
  Banner,
  Button,
  Field,
  Note,
  Pill,
  Section,
  inputClass,
} from "../../components/ui/primitives";
import { useViewer, zoneOf } from "../identity/useViewer";
import {
  money,
  moment,
  originWords,
  ownerWords,
  postedWords,
  typeWords,
  visibilityWords,
} from "./wording";

const LINK_BUTTON =
  "rounded-md border border-line-strong px-4 py-2 text-sm font-semibold text-text";

function refusalOf(error: unknown): string | null {
  return error instanceof ApiError ? error.message : null;
}

export function AccountScreen(): JSX.Element {
  const client = useQueryClient();
  const navigate = useNavigate();
  const viewer = useViewer();
  const { accountId = "" } = useParams();
  const [chosen, setChosen] = useState<Visibility | null>(null);
  const [memberId, setMemberId] = useState("");

  const zone = zoneOf(viewer.data);
  const viewerMemberId = viewer.data?.member.id ?? null;
  const currency = viewer.data?.household.currency ?? "USD";
  const mayWrite = viewer.data !== undefined && viewer.data.member.role !== "VIEWER";

  const account = useQuery({
    queryKey: ["account", accountId],
    queryFn: () => readAccount(accountId),
  });
  const rows = useQuery({
    queryKey: ["account-transactions", accountId],
    queryFn: () => readAccountTransactions(accountId),
  });
  const grants = useQuery({
    queryKey: ["account-grants", accountId],
    queryFn: () => readGrants(accountId),
  });
  const members = useQuery({ queryKey: ["members"], queryFn: readMembers });

  const afterWriting = (): void => {
    void client.invalidateQueries();
  };
  const setVisibility = useMutation({
    mutationFn: (wanted: Visibility) => changeVisibility(accountId, wanted),
    onSuccess: () => {
      setChosen(null);
      afterWriting();
    },
  });
  const open = useMutation({
    mutationFn: (member: string) => grantAccess(accountId, member),
    onSuccess: () => {
      setMemberId("");
      afterWriting();
    },
  });
  const close = useMutation({
    mutationFn: (member: string) => revokeAccess(accountId, member),
    onSuccess: afterWriting,
  });
  const archive = useMutation({
    mutationFn: () => archiveAccount(accountId),
    onSuccess: () => {
      afterWriting();
      void navigate("/transactions/accounts");
    },
  });
  const remove = useMutation({
    mutationFn: () => deleteAccount(accountId),
    onSuccess: () => {
      afterWriting();
      void navigate("/transactions/accounts");
    },
  });

  if (account.isPending) {
    return (
      <Section>
        <span className="sr-only">Loading the account</span>
        <div className="skeleton h-40" aria-hidden="true" />
      </Section>
    );
  }

  const unreadable = refusalOf(account.error);
  if (unreadable !== null) {
    return (
      <div className="flex flex-col gap-6">
        <Banner title="This account could not be read" tone="alert">
          {unreadable}
        </Banner>
      </div>
    );
  }

  const held = account.data?.account;
  if (held === undefined) {
    return (
      <Banner title="This account could not be read" tone="alert">
        The API answered without an account.
      </Banner>
    );
  }

  const mine = held.owner_member_id === viewerMemberId;
  const membersHeld = members.data?.members ?? [];
  const granted = grants.data?.grants ?? [];
  const refused =
    refusalOf(archive.error) ??
    refusalOf(remove.error) ??
    refusalOf(setVisibility.error) ??
    refusalOf(open.error) ??
    refusalOf(close.error);
  const subtitle = [
    typeWords(held.type),
    held.institution_name,
    `owned by ${ownerWords(held.owner_member_id, viewerMemberId)}`,
    visibilityWords(held.visibility),
    held.linked ? "linked" : "manual",
  ]
    .filter((each): each is string => each !== null && each !== "")
    .join(" · ");

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="m-0 text-2xl font-semibold">{held.name}</h1>
          <p className="mt-1 text-sm text-text-muted">{subtitle}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link className={LINK_BUTTON} to="/transactions/import">
            Import a file
          </Link>
          {mayWrite && held.status === "ACTIVE" ? (
            <Link
              className="rounded-md border border-primary-strong bg-primary-strong px-4 py-2 text-sm font-semibold text-on-primary"
              to={`/transactions/new?account_id=${held.id}`}
            >
              Add a transaction
            </Link>
          ) : null}
        </div>
      </div>

      {refused === null ? null : <Banner title={refused} tone="alert" />}

      <Section>
        <h2 className="mt-0 mb-4 text-lg font-semibold">Balance</h2>
        <p className="m-0">
          <span className="money text-3xl font-semibold">
            {held.balance === null ? "—" : money(held.balance.minor_units, held.balance.currency)}
          </span>
        </p>
        <Note>
          {held.balance === null
            ? "No balance is known for this account yet."
            : `as of ${
                held.balance.as_of === null
                  ? moment(held.balance.taken_at, zone)
                  : postedWords(held.balance.as_of)
              }${
                held.balance.last_synced_at === null
                  ? ""
                  : ` · last synced ${moment(held.balance.last_synced_at, zone)}`
              }`}
        </Note>
        <Note>
          A manual account&apos;s balance is its opening balance plus its non-deleted transactions,
          recomputed rather than stored (`ACC-R15`). A linked account&apos;s is the snapshot with the
          latest balance date, not the latest one written, and money owed on a credit card or a loan
          is negative (`ACC-R02`, `ACC-R14`).
        </Note>
      </Section>

      <Section>
        <h2 className="mt-0 mb-4 text-lg font-semibold">Recent transactions</h2>
        <table className="w-full min-w-[32rem] border-collapse text-sm">
          <thead>
            <tr className="text-left text-text-muted">
              {["Date", "Description", "Source", "Amount"].map((heading) => (
                <th scope="col" className="border-b border-line p-2" key={heading}>
                  {heading}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {(rows.data?.transactions ?? []).map((row) => (
              <tr key={row.id}>
                <td className="border-b border-line p-2">{postedWords(row.posted_date)}</td>
                <td className="border-b border-line p-2">{row.description}</td>
                <td className="border-b border-line p-2">
                  <Pill>{originWords(row.origin)}</Pill>
                  {row.excluded_from_reports ? (
                    <span className="ml-2 text-xs text-text-muted">out of reports</span>
                  ) : null}
                </td>
                <td className="border-b border-line p-2 text-right">
                  <span className="money">{money(row.amount_minor, currency)}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {(rows.data?.transactions ?? []).length === 0 ? (
          <Note>This account holds no transaction you may read.</Note>
        ) : null}
        <p className="mt-4">
          <Link className="text-accent-text underline" to={`/transactions?account_id=${held.id}`}>
            See all of this account&apos;s rows in the list
          </Link>
        </p>
      </Section>

      <Section>
        <h2 className="mt-0 mb-4 text-lg font-semibold">Who may see it</h2>
        <div className="flex flex-wrap items-end gap-4">
          <Field
            label="Visibility"
            htmlFor="visibility"
            hint="Only the owning member changes this (ACC-R04)."
          >
            <select
              className={inputClass()}
              id="visibility"
              disabled={!mine}
              value={chosen ?? held.visibility}
              onChange={(event) => setChosen(event.target.value as Visibility)}
            >
              <option value="SHARED">Shared — every member of the household may see it</option>
              <option value="PRIVATE">Private — only the owner, and the members granted</option>
            </select>
          </Field>
          {mayWrite && mine ? (
            <Button
              disabled={chosen === null || chosen === held.visibility}
              onClick={() => {
                if (chosen !== null) {
                  setVisibility.mutate(chosen);
                }
              }}
            >
              Save the visibility
            </Button>
          ) : null}
        </div>
        <Note>
          While an account is Shared it appears in every member&apos;s list, balance and net worth,
          and its transactions are theirs to read — a Viewer&apos;s to read only (`ACC-R09`,
          `ACC-R13`). While it is Private another member sees nothing of it, and no role is an
          exception, an Owner&apos;s included (`ACC-R11`).
        </Note>

        {held.visibility !== "PRIVATE" ? null : (
          <div className="mt-6">
            <table className="w-full min-w-[32rem] border-collapse text-sm">
              <caption className="mb-2 text-left text-xs font-semibold uppercase tracking-wide text-text-muted">
                Granted to
              </caption>
              <thead>
                <tr className="text-left text-text-muted">
                  <th scope="col" className="border-b border-line p-2">
                    Member
                  </th>
                  <th scope="col" className="border-b border-line p-2">
                    Actions
                  </th>
                </tr>
              </thead>
              <tbody>
                {granted.map((grant: GrantFacts) => (
                  <tr key={grant.member_id}>
                    <td className="border-b border-line p-2">
                      {memberWords(membersHeld, grant.member_id)}
                    </td>
                    <td className="border-b border-line p-2">
                      {mayWrite && mine ? (
                        <Button variant="quiet" onClick={() => close.mutate(grant.member_id)}>
                          Remove
                        </Button>
                      ) : null}
                    </td>
                  </tr>
                ))}
                {granted.length === 0 ? (
                  <tr>
                    <td className="border-b border-line p-2 text-text-muted" colSpan={2}>
                      Nobody else may see this account.
                    </td>
                  </tr>
                ) : null}
              </tbody>
            </table>

            {mayWrite && (mine || viewer.data?.member.role === "OWNER") ? (
              <div className="mt-4 flex flex-wrap items-end gap-4">
                <Field
                  label="Grant access to a member"
                  htmlFor="grant-member"
                  hint={
                    members.error === undefined
                      ? "The owning member or an Owner of the household may add and remove a grant (ACC-R10)."
                      : "The member list is an Owner's screen, so this asks for the member's id."
                  }
                >
                  {members.error === undefined ? (
                    <select
                      className={inputClass()}
                      id="grant-member"
                      value={memberId}
                      onChange={(event) => setMemberId(event.target.value)}
                    >
                      <option value="">Choose a member…</option>
                      {membersHeld
                        .filter((member) => member.id !== held.owner_member_id)
                        .map((member) => (
                          <option key={member.id} value={member.id}>
                            {`${member.display_name} (${member.login_name})`}
                          </option>
                        ))}
                    </select>
                  ) : (
                    <input
                      className={inputClass()}
                      id="grant-member"
                      value={memberId}
                      onChange={(event) => setMemberId(event.target.value)}
                    />
                  )}
                </Field>
                <Button disabled={memberId === ""} onClick={() => open.mutate(memberId)}>
                  Grant access
                </Button>
              </div>
            ) : null}
          </div>
        )}
      </Section>

      {mayWrite ? (
        <Section>
          <h2 className="mt-0 mb-3 text-lg font-semibold">Archive or delete</h2>
          <div className="flex flex-wrap gap-2">
            <Button variant="quiet" onClick={() => archive.mutate()}>
              Archive this account
            </Button>
            <Button variant="quiet" onClick={() => remove.mutate()}>
              Delete this account
            </Button>
          </div>
          <Note>
            An account with any transaction is archived, never deleted (`ACC-R06`). A manual account
            with no transaction goes for good, and the audit trail keeps one record naming it and the
            member who did it (`ACC-R07`). An account holding a transfer link is refused both acts,
            and the refusal names how many links block it (`ACC-R08`).
          </Note>
        </Section>
      ) : null}
    </div>
  );
}

/** A granted member's name, where the member list is readable, and their id where it is not. */
function memberWords(
  members: readonly { id: string; display_name: string; login_name: string }[],
  memberId: string,
): string {
  const held = members.find((each) => each.id === memberId);
  return held === undefined ? memberId.slice(0, 8) : `${held.display_name} (${held.login_name})`;
}

/**
 * The accounts screen: the net worth, the active list, the archived list and the one form.
 *
 * `ACC-R17` is why the net worth says how many accounts it covers, and `ACC-R11` is why it says
 * nothing else: the sentence is "Net worth · 4 accounts" and the line under it stops there — no count
 * of what is hidden, no asterisk (decision 2 of the mock sheet). The words are the member's of
 * 2026-12-08, which shortened "the 4 accounts you may see" to "4 accounts". Every balance is
 * drawn with the time it was taken and a linked account's last sync (`ACC-R16`), and an archived
 * account has a list of its own because `ACC-R06` hides it from the default one while keeping its
 * whole history.
 *
 * What the screen does not draw, and says so in its own note: an account's transaction count, which
 * no route reports, and a way to bring an archived account back, which no requirement asks for and no
 * route does. Both are in the slice's note rather than faked here.
 *
 * **Archiving a row asks first (`ACC-R71`).** The row's own *Archive* sends nothing: it opens the
 * account's own confirmation, with the act's own word to be typed (`ACC-R59`), which is the same
 * `AccountEndingDialog` the account's page opens — one act, one dialog, one set of words. A cancelled
 * confirmation sends nothing and leaves the account exactly as it is.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent, type JSX } from "react";
import { Link } from "react-router";

import {
  type AccountFacts,
  type AccountStatus,
  type AccountType,
  type Visibility,
  archiveAccount,
  createAccount,
  readAccounts,
  readNetWorth,
} from "../../lib/api/accounts";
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
import { useViewer, zoneOf } from "../identity/useViewer";
import { AccountEndingDialog } from "./AccountEndingDialog";
import { TYPE_WORDS, money, moment, ownerWords, postedWords, typeWords, visibilityWords } from "./wording";

const LINK_BUTTON =
  "rounded-md border border-line-strong px-4 py-2 text-sm font-semibold text-text";

/** What the form holds, as the strings a member typed. */
type NewAccount = {
  name: string;
  type: AccountType;
  institution_name: string;
  opening_balance: string;
  visibility: Visibility;
};

const A_NEW_ACCOUNT: NewAccount = {
  name: "",
  type: "CHECKING",
  institution_name: "",
  opening_balance: "0.00",
  visibility: "SHARED",
};

/** `ACC-R16`: when the balance was taken, and for a linked account when it last synced. */
function balanceWords(account: AccountFacts, timeZone: string): string {
  const balance = account.balance;
  if (balance === null) {
    return "no balance yet";
  }
  const taken =
    balance.as_of === null ? moment(balance.taken_at, timeZone) : postedWords(balance.as_of);
  const synced =
    balance.last_synced_at === null
      ? ""
      : ` · last synced ${moment(balance.last_synced_at, timeZone)}`;
  return `as of ${taken}${synced}`;
}

/** What an account is, in words: its type, its institution and whether it is linked (`ACC-R01`). */
function accountWords(account: AccountFacts): string {
  const parts = [
    typeWords(account.type),
    account.institution_name,
    account.linked ? "linked" : "manual",
  ].filter((each): each is string => each !== null && each !== "");
  return parts.join(" · ");
}

export function AccountsScreen(): JSX.Element {
  const client = useQueryClient();
  const viewer = useViewer();
  const [held, setHeld] = useState<NewAccount>(A_NEW_ACCOUNT);
  const [refused, setRefused] = useState<ApiError | null>(null);
  // `ACC-R71`: the account a row's *Archive* would end, held while the account's own confirmation is
  // open, and the refusal it met. The refusal is the dialog's rather than the form's, because that is
  // where the act was asked.
  const [archiving, setArchiving] = useState<AccountFacts | null>(null);
  const [archiveRefusal, setArchiveRefusal] = useState<string | null>(null);

  const zone = zoneOf(viewer.data);
  const memberId = viewer.data?.member.id ?? null;
  const mayWrite = viewer.data !== undefined && viewer.data.member.role !== "VIEWER";

  const worth = useQuery({ queryKey: ["net-worth"], queryFn: readNetWorth });
  const accounts = useQuery({ queryKey: ["accounts"], queryFn: () => readAccounts() });
  const archived = useQuery({
    queryKey: ["archived-accounts"],
    queryFn: () => readAccounts("ARCHIVED" as AccountStatus),
  });

  const afterWriting = (): void => {
    void client.invalidateQueries();
  };
  const add = useMutation({
    mutationFn: (submission: NewAccount) =>
      createAccount({
        name: submission.name,
        type: submission.type,
        opening_balance: submission.opening_balance,
        visibility: submission.visibility,
        ...(submission.institution_name === ""
          ? {}
          : { institution_name: submission.institution_name }),
      }),
    onSuccess: () => {
      setHeld(A_NEW_ACCOUNT);
      setRefused(null);
      afterWriting();
    },
    onError: (error: unknown) => {
      setRefused(error instanceof ApiError ? error : null);
    },
  });
  const archive = useMutation({
    mutationFn: (accountId: string) => archiveAccount(accountId),
    onSuccess: () => {
      // The account left the list, so the confirmation has nothing left to ask about.
      setArchiving(null);
      setArchiveRefusal(null);
      afterWriting();
    },
    onError: (error: unknown) => {
      // `ACC-R71`: the refusal is drawn inside the confirmation that asked for the act.
      setArchiveRefusal(error instanceof ApiError ? error.message : null);
    },
  });

  function submit(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    add.mutate(held);
  }

  if (accounts.isPending) {
    return (
      <Section>
        <span className="sr-only">Loading the accounts</span>
        <div className="skeleton h-40" aria-hidden="true" />
      </Section>
    );
  }

  const unreadable = accounts.error instanceof ApiError ? accounts.error.message : null;
  if (unreadable !== null) {
    return (
      <div className="flex flex-col gap-6">
        <h1 className="m-0 text-2xl font-semibold">Accounts</h1>
        <Banner title="The accounts could not be read" tone="alert">
          {unreadable}
        </Banner>
        <div>
          <Button onClick={() => void accounts.refetch()}>Try again</Button>
        </div>
      </div>
    );
  }

  const active = accounts.data?.accounts ?? [];
  const kept = archived.data?.accounts ?? [];
  const covered = worth.data?.net_worth.account_count ?? active.length;
  const worthFacts = worth.data?.net_worth;
  const coverWords = `${covered} ${covered === 1 ? "account" : "accounts"}`;

  function rowOf(account: AccountFacts, isArchived: boolean): JSX.Element {
    return (
      <tr key={account.id}>
        <td className="border-b border-line p-2">
          <span className="block font-semibold">{account.name}</span>
          <span className="block text-xs text-text-muted">{accountWords(account)}</span>
        </td>
        <td className="border-b border-line p-2">
          {ownerWords(account.owner_member_id, memberId)}
        </td>
        {isArchived ? null : (
          <td className="border-b border-line p-2">{visibilityWords(account.visibility)}</td>
        )}
        {isArchived ? null : (
          <td className="border-b border-line p-2 text-right">
            <span className="block money">
              {account.balance === null
                ? "—"
                : money(account.balance.minor_units, account.balance.currency)}
            </span>
            <span className="block text-xs text-text-muted">{balanceWords(account, zone)}</span>
          </td>
        )}
        <td className="border-b border-line p-2">
          <span className="flex flex-wrap gap-2">
            <Link className={LINK_BUTTON} to={`/accounts/${account.id}`}>
              Open
            </Link>
            {mayWrite && !isArchived ? (
              <Button
                variant="quiet"
                onClick={() => {
                  setArchiveRefusal(null);
                  setArchiving(account);
                }}
              >
                Archive
              </Button>
            ) : null}
          </span>
        </td>
      </tr>
    );
  }

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="m-0 text-2xl font-semibold">Accounts</h1>
          <p className="mt-1 text-sm text-text-muted">Your accounts and their balances.</p>
        </div>
        <Link className={LINK_BUTTON} to="/transactions/import">
          Import a file
        </Link>
      </div>

      <Section>
        <Totals>
          <TotalsItem
            label={`Net worth · ${coverWords}`}
            value={worthFacts === undefined ? "—" : money(worthFacts.minor_units, worthFacts.currency)}
          />
          <TotalsItem
            label="Accounts"
            value={`${active.length} active · ${kept.length} archived`}
          />
          {worthFacts === undefined || worthFacts.without_a_balance === 0 ? null : (
            <TotalsItem
              label="Without a balance yet"
              value={String(worthFacts.without_a_balance)}
            />
          )}
        </Totals>
      </Section>

      {active.length === 0 && kept.length === 0 ? (
        <Section>
          <Placeholder title="No accounts yet">
            <p>Add an account to start recording transactions, or import a file.</p>
          </Placeholder>
        </Section>
      ) : null}

      {active.length === 0 ? null : (
        <Section>
          <h2 className="mt-0 mb-4 text-lg font-semibold">Active accounts</h2>
          <table className="w-full min-w-[48rem] border-collapse text-sm">
            <thead>
              <tr className="text-left text-text-muted">
                {["Account", "Owner", "Visibility", "Balance", "Actions"].map((heading) => (
                  <th
                    scope="col"
                    className={`border-b border-line p-2${heading === "Balance" ? " text-right" : ""}`}
                    key={heading}
                  >
                    {heading}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>{active.map((account) => rowOf(account, false))}</tbody>
          </table>
        </Section>
      )}

      {kept.length === 0 ? null : (
        <Section>
          <h2 className="mt-0 mb-4 text-lg font-semibold">{`Archived — ${kept.length}`}</h2>
          <Note>
            Archived accounts are hidden from new entries and from this list by default. Their whole
            history is kept.
          </Note>
          <table className="mt-4 w-full min-w-[32rem] border-collapse text-sm">
            <thead>
              <tr className="text-left text-text-muted">
                {["Account", "Owner", "Actions"].map((heading) => (
                  <th scope="col" className="border-b border-line p-2" key={heading}>
                    {heading}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>{kept.map((account) => rowOf(account, true))}</tbody>
          </table>
        </Section>
      )}

      {mayWrite ? (
        <Section>
          <h2 className="mt-0 mb-4 text-lg font-semibold">Add an account</h2>
          <form className="grid grid-cols-1 gap-4 md:grid-cols-2" onSubmit={submit}>
            <Field
              label="Name"
              htmlFor="new-name"
              error={refused?.field === "name" ? refused.message : null}
            >
              <input
                className={inputClass(refused?.field === "name")}
                id="new-name"
                value={held.name}
                onChange={(event) => setHeld({ ...held, name: event.target.value })}
              />
            </Field>
            <Field
              label="Type"
              htmlFor="new-type"
              // `ACC-R02`: the one type whose meaning changes what Spendle offers, so the form says what
              // it is without the box being opened (the drawing's own sentence).
              hint="A wallet is an account at a payment service, such as PayPal or Venmo. Spendle offers to link its purchases to the rows that paid for them."
            >
              <select
                className={inputClass()}
                id="new-type"
                value={held.type}
                onChange={(event) =>
                  setHeld({ ...held, type: event.target.value as AccountType })
                }
              >
                {Object.entries(TYPE_WORDS).map(([value, words]) => (
                  <option key={value} value={value}>
                    {words}
                  </option>
                ))}
              </select>
            </Field>
            <Field label="Institution (optional)" htmlFor="new-institution">
              <input
                className={inputClass()}
                id="new-institution"
                value={held.institution_name}
                onChange={(event) => setHeld({ ...held, institution_name: event.target.value })}
              />
            </Field>
            <Field
              label="Opening balance"
              htmlFor="new-opening"
              error={refused?.field === "opening_balance" ? refused.message : null}
            >
              <input
                className={inputClass(refused?.field === "opening_balance")}
                id="new-opening"
                value={held.opening_balance}
                onChange={(event) => setHeld({ ...held, opening_balance: event.target.value })}
              />
            </Field>
            <Field
              label="Visibility"
              htmlFor="new-visibility"
              error={refused?.field === "visibility" ? refused.message : null}
            >
              <select
                className={inputClass(refused?.field === "visibility")}
                id="new-visibility"
                value={held.visibility}
                onChange={(event) =>
                  setHeld({ ...held, visibility: event.target.value as Visibility })
                }
              >
                <option value="SHARED">Shared — every member of the household may see it</option>
                <option value="PRIVATE">Private — only you, and the members you grant</option>
              </select>
            </Field>
            <div className="flex items-end">
              <Button type="submit" disabled={add.isPending}>
                Add account
              </Button>
            </div>
          </form>
          {refused === null || refused.field !== null ? null : (
            <Banner title={refused.message} tone="alert" />
          )}
        </Section>
      ) : null}

      {/* `ACC-R71` and `ACC-R59`: the account's own confirmation, opened from its row rather than from
          its page. The act is the dialog's own press, and the act's own word is typed before that press
          is available, because the account leaves the list and the deletion has no undo. */}
      {archiving === null ? null : (
        <AccountEndingDialog
          account={archiving}
          ending="ARCHIVE"
          refusal={archiveRefusal}
          pending={archive.isPending}
          onCancel={() => {
            setArchiving(null);
            setArchiveRefusal(null);
          }}
          onConfirm={() => archive.mutate(archiving.id)}
        />
      )}
    </div>
  );
}

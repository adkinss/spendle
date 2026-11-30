/**
 * The accounts screen: the net worth, the active list, the archived list and the one form.
 *
 * `ACC-R17` is why the net worth says how many accounts it covers, and `ACC-R11` is why it says
 * nothing else: the sentence is "Net worth · the 4 accounts you may see" and the line under it stops
 * there — no count of what is hidden, no asterisk (decision 2 of the mock sheet). Every balance is
 * drawn with the time it was taken and a linked account's last sync (`ACC-R16`), and an archived
 * account has a list of its own because `ACC-R06` hides it from the default one while keeping its
 * whole history.
 *
 * What the screen does not draw, and says so in its own note: an account's transaction count, which
 * no route reports, and a way to bring an archived account back, which no requirement asks for and no
 * route does. Both are in the slice's note rather than faked here.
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
    onSuccess: afterWriting,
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
  const coverWords = `${covered} ${covered === 1 ? "account" : "accounts"} you may see`;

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
            <Link className={LINK_BUTTON} to={`/transactions/accounts/${account.id}`}>
              Open
            </Link>
            {mayWrite && !isArchived ? (
              <Button variant="quiet" onClick={() => archive.mutate(account.id)}>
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
          <p className="mt-1 text-sm text-text-muted">
            The accounts your household tracks, what each of them holds, and who may see it.
          </p>
        </div>
        <Link className={LINK_BUTTON} to="/transactions/import">
          Import a file
        </Link>
      </div>

      <Section>
        <Totals>
          <TotalsItem
            label={`Net worth · the ${coverWords}`}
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
        <Note>
          Net worth adds up the current balances of the accounts you may see (`ACC-R15`, `ACC-R17`),
          and the figure covers the {coverWords} and nothing else — what you may not read is not
          counted here and is not reported as missing (`ACC-R11`).
        </Note>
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
                  <th scope="col" className="border-b border-line p-2" key={heading}>
                    {heading}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>{active.map((account) => rowOf(account, false))}</tbody>
          </table>
          <Note>
            A credit card&apos;s or a loan&apos;s negative balance is money owed (`ACC-R02`), and a
            balance is always shown with the time it was taken (`ACC-R16`).
          </Note>
        </Section>
      )}

      {kept.length === 0 ? null : (
        <Section>
          <h2 className="mt-0 mb-4 text-lg font-semibold">{`Archived — ${kept.length}`}</h2>
          <Note>
            Archived accounts are hidden from new entries and from this list by default. Their whole
            history is kept (`ACC-R06`).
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
          <Note>
            There is no control here that brings an archived account back, because nothing in `002`
            asks for one and no route does it.
          </Note>
        </Section>
      )}

      {mayWrite ? (
        <Section>
          <h2 className="mt-0 mb-4 text-lg font-semibold">Add an account</h2>
          <form className="grid grid-cols-1 gap-4 md:grid-cols-2" onSubmit={submit}>
            <Field
              label="Name"
              htmlFor="new-name"
              hint="1 to 64 characters, and unlike any other active account of the household (ACC-R03)."
              error={refused?.field === "name" ? refused.message : null}
            >
              <input
                className={inputClass(refused?.field === "name")}
                id="new-name"
                value={held.name}
                onChange={(event) => setHeld({ ...held, name: event.target.value })}
              />
            </Field>
            <Field label="Type" htmlFor="new-type">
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
              hint="A manual account's balance is its opening balance plus its non-deleted transactions (ACC-R15)."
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
              hint="Set once, here. While it is Private only you may change it, and only you may see it (ACC-R04)."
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
          <Note>
            Any active member may add a manual account. Adding a linked one is an Owner&apos;s, because
            it means managing a connection — that screen arrives with phase 3 (`ACC-R05`).
          </Note>
        </Section>
      ) : null}
    </div>
  );
}

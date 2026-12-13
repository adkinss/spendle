/**
 * One pair, read on its own: the purchase and the funding, and the unlink (`ACC-R78`, `ACC-R79`).
 *
 * `ACC-R79` is the read this page is: the link's id, the instant it was made and its two ends, each
 * with the facts a row's own read gives a transaction. The page is that read and **one press** — the
 * unlink `ACC-R71` asks to be confirmed and `ACC-R75` gives the meaning of — and it writes nothing
 * else: a member who wants to change a row goes to the row's own editor, which the list links to.
 *
 * **The two ends are named by their role**, *The purchase* and *The funding*, which are `ACC-R72`'s
 * own words, because a paid-through pair is not money moving from one side to the other. Each carries
 * the sub line the drawing's decision 4 names — *Paid with Everyday Checking* on the purchase, *Paid
 * through PayPal* on the funding — and the funding's also says what it does to the figures, because
 * `ACC-R74` leaves it out of every one of them and that is the question a member opens a pair to ask.
 *
 * **Four states stand beside the pair**, drawn by `docs/mocks/phase-22-paid-through/pair.html`,
 * because a page opened from a row has no row to fall back on: the read in flight, the read failed, a
 * Viewer, and the pair gone. The last of them is not a state of this page at all: after the unlink the
 * pair no longer exists, so the page returns to the list, where both rows are ordinary rows again
 * (decision 4 of `docs/amendments/002-accounts-transactions-the-pair-view.md`).
 *
 * **The refusal is the read's own** (`ACC-R79`): a link nobody holds and a link whose account the
 * viewer may not read are refused the same way, in the same words, so nothing here says which of the
 * two it was — the page draws the API's sentence and the one sentence the drawing puts under it.
 *
 * **Two limits are stated here rather than discovered later.** The failure state's second sentence is
 * the drawing's, and it names the unlinked case only: it is the answer's own sentence above it that
 * says what happened, and this page adds nothing to it. And the page names an end's account from the
 * accounts read, as the list does, so an account that read does not hold is shown by its id.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type JSX } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { Banner, Button, Section } from "../../components/ui/primitives";
import { ApiError } from "../../lib/api/client";
import {
  type AccountFacts,
  type TransactionFacts,
  readAccounts,
  readPaidThroughLink,
  removePaidThroughLink,
} from "../../lib/api/accounts";
import { useViewer } from "../identity/useViewer";
import { AccountName } from "./AccountName";
import { useCategoryList } from "./categories";
import { ConfirmDialog } from "./ConfirmDialog";
import { UNLINK_WORDS } from "./linkWording";
import { money, moment, originWords, postedWords } from "./wording";

/** The class a control that navigates wears, so a link and a button look like the same thing. */
const LINK_BUTTON = "rounded-md border border-line-strong px-4 py-2 text-sm font-semibold text-text";

/** Where the list lives, which is where this page returns to after the unlink (`ACC-R78`). */
const THE_LIST = "/transactions";

/** One end of the pair: the role `ACC-R72` gives it, its sub line, and its own row's facts. */
function EndOfThePair({
  role,
  sub,
  row,
  names,
  currency,
  categoryName,
}: {
  role: string;
  sub: string;
  row: TransactionFacts;
  names: Map<string, AccountFacts>;
  currency: string;
  categoryName: string;
}): JSX.Element {
  return (
    <div className="rounded-md border border-line p-4">
      <h3 className="mt-0 mb-1 text-base font-semibold">{role}</h3>
      <p className="mt-0 mb-4 text-xs text-text-muted">{sub}</p>
      <dl className="grid grid-cols-[7rem_1fr] gap-x-4 gap-y-2 text-sm">
        <dt className="text-text-muted">Date</dt>
        <dd className="m-0">{postedWords(row.posted_date)}</dd>
        <dt className="text-text-muted">Description</dt>
        <dd className="m-0">{row.description}</dd>
        <dt className="text-text-muted">Account</dt>
        <dd className="m-0">
          <AccountName account={names.get(row.account_id)} id={row.account_id} />
        </dd>
        <dt className="text-text-muted">Category</dt>
        <dd className="m-0">{categoryName}</dd>
        <dt className="text-text-muted">Source</dt>
        <dd className="m-0">{originWords(row.origin)}</dd>
        <dt className="text-text-muted">Amount</dt>
        <dd className="money m-0">{money(row.amount_minor, currency)}</dd>
      </dl>
    </div>
  );
}

export function PaidThroughPairScreen(): JSX.Element {
  const navigate = useNavigate();
  const client = useQueryClient();
  const viewer = useViewer();
  const { linkId = "" } = useParams();
  const [asking, setAsking] = useState(false);
  const [refusal, setRefusal] = useState<string | null>(null);

  const pair = useQuery({
    queryKey: ["paid-through", linkId],
    queryFn: () => readPaidThroughLink(linkId),
  });
  // The names of the two accounts, as the list reads them: the pair's read names each end's account by
  // id, and the id is what a screen shows when the read does not hold that account.
  const accounts = useQuery({ queryKey: ["accounts"], queryFn: () => readAccounts() });
  const categories = useCategoryList();

  const currency = viewer.data?.household.currency ?? "USD";
  const timeZone = viewer.data?.time_zone ?? "UTC";
  const mayWrite = viewer.data !== undefined && viewer.data.member.role !== "VIEWER";

  const unlink = useMutation({
    mutationFn: () => removePaidThroughLink(linkId),
    onSuccess: () => {
      // The pair is gone, so this page has nothing left to show: the two rows are ordinary rows of the
      // list, which is where both of them are read (`ACC-R75`).
      void client.invalidateQueries();
      navigate(THE_LIST);
    },
    onError: (error: unknown) => {
      // `ACC-R71`: the refusal is drawn inside the confirmation that asked for the act.
      setRefusal(error instanceof ApiError ? error.message : null);
    },
  });

  if (pair.data === undefined && pair.error == null) {
    return (
      <Section>
        <span className="sr-only">Loading the pair</span>
        <div className="skeleton h-40" aria-hidden="true" />
      </Section>
    );
  }

  const refused = pair.error instanceof ApiError ? pair.error.message : null;
  if (refused !== null) {
    return (
      <div className="flex flex-col gap-6">
        <h1 className="m-0 text-2xl font-semibold">One purchase paid through a wallet</h1>
        {/* `SPD-R27`: the failure is named, and it is the answer's own sentence rather than one this
            page invents. The sentence under it is the drawing's, and it is the only thing this page
            says about which pair is missing (`ACC-R79` refuses both cases the same way). */}
        <Banner title={refused} tone="alert">
          You may have unlinked it already. Open the transactions and look for the two rows.
        </Banner>
        <div className="flex flex-wrap gap-2">
          <Button onClick={() => void pair.refetch()}>Try again</Button>
          <Link className={LINK_BUTTON} to={THE_LIST}>
            Back to the transactions
          </Link>
        </div>
      </div>
    );
  }

  const held = pair.data;
  if (held === undefined) {
    // Unreachable: the read has answered, so it answered with a pair. It stands so that the two ends
    // below are read off a value the type system knows is there rather than off an assertion.
    return <></>;
  }

  const names = new Map((accounts.data?.accounts ?? []).map((one) => [one.id, one]));
  const wallet = names.get(held.purchase.account_id)?.name ?? held.purchase.account_id;
  const funder = names.get(held.funding.account_id)?.name ?? held.funding.account_id;

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="m-0 text-2xl font-semibold">One purchase paid through a wallet</h1>
          <p className="mt-1 text-sm text-text-muted">Two rows in two accounts, counted once.</p>
        </div>
        {/* Decision 6 of the mock sheet: a way back that is not the browser's, in the page's header. */}
        <Link className={LINK_BUTTON} to={THE_LIST}>
          Back to the transactions
        </Link>
      </div>

      <Section>
        <h2 className="mt-0 mb-2 text-lg font-semibold">The pair</h2>
        <p className="mt-0 mb-4 text-sm text-text-muted">
          {`Spendle linked these two rows on ${moment(held.paid_through.created_at, timeZone)}.`}
        </p>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <EndOfThePair
            role="The purchase"
            sub={`Paid with ${funder}`}
            row={held.purchase}
            names={names}
            currency={currency}
            categoryName={categories.nameOf(held.purchase.category_id)}
          />
          <EndOfThePair
            role="The funding"
            // `ACC-R74`: the funding is left out of every figure, and a member who opens a pair is
            // asking exactly that question.
            sub={`Paid through ${wallet} · not counted as spending`}
            row={held.funding}
            names={names}
            currency={currency}
            categoryName={categories.nameOf(held.funding.category_id)}
          />
        </div>
      </Section>

      {/* `ACC-R71`, `ACC-R75`: the page's own act, above the explanation so that it is in the capture
          and above the fold of every screen (decision 5 of the mock sheet). A Viewer is offered no
          press at all, rather than one the API would refuse (`ACC-R13`). */}
      {mayWrite ? (
        <Section>
          <h2 className="mt-0 mb-4 text-lg font-semibold">Unlink</h2>
          <Button
            variant="danger"
            onClick={() => {
              setRefusal(null);
              setAsking(true);
            }}
          >
            {UNLINK_WORDS.paid_through.confirm}
          </Button>
          <p className="mt-3 mb-0 text-xs text-text-muted">
            The press opens a confirmation that names the act. It sends nothing until you confirm it.
            Spendle then counts the funding as spending again, and both rows are ordinary rows.
          </p>
        </Section>
      ) : null}

      <Section>
        <h2 className="mt-0 mb-4 text-lg font-semibold">What the figures do</h2>
        <p className="m-0 text-sm text-text-muted">
          Spendle counts the purchase as ordinary spending or income, in its own category. It leaves
          the funding out of the month's figures, the category totals, the bills it detects, the
          forecast and the insights. Both rows stay in their account's lists and balances, because the
          money did leave the bank and did reach the merchant.
        </p>
      </Section>

      {asking ? (
        <ConfirmDialog
          title={UNLINK_WORDS.paid_through.title}
          body={UNLINK_WORDS.paid_through.body}
          confirmLabel={UNLINK_WORDS.paid_through.confirm}
          confirmSkin="danger"
          refusal={refusal}
          pending={unlink.isPending}
          onCancel={() => {
            setAsking(false);
            setRefusal(null);
          }}
          onConfirm={() => unlink.mutate()}
        />
      ) : null}
    </div>
  );
}

/**
 * The two lists beside the charts: the next thirty days, and the month taken apart by category.
 *
 * **Upcoming Bills** is `DSH-R19`: each date with its bill, its amount, its date, its state in words
 * and its account, a count of what is due, and a link to the Bills screen — and with nothing due it
 * says so rather than showing an empty box (`DSH-S20`). It is about *now* whatever month is shown,
 * because an upcoming date is about now (`BIL-R33`, decision 5 of the approved folder).
 *
 * **Categorized Spending** is `DSH-R20`: the month's spending per category, largest first (the order
 * is the panel's own, decided where its rows are assembled), each with its name and its amount, and
 * uncategorized spending as a row of its own rather than folded into a category (`CAT-R33`). A
 * category that spent nothing this month is not listed. A row past the household's own usual says
 * how much more it has spent, on one line, with its words as well as its colour (`DSH-R10`) — and
 * that mark is the one fact here a panel was *told*, since `INS-R17` owns the rule.
 *
 * Both lists draw money going out without its minus, because their headings already say so, and a
 * refund that outweighs a category's spending keeps its plus (`DSH-R09`, `DSH-S29`).
 */
import type { JSX } from "react";
import { Link } from "react-router";

import type { CategoryAmountFacts, PanelFacts } from "../../lib/api/dashboard";
import { asCategories, asUpcoming } from "./figures";
import {
  billWords,
  moreThanUsualWords,
  NOTHING_DUE,
  nothingYetWords,
  spentWords,
} from "./wording";

/** `DSH-R19`: one date, its state in words, its account, and its amount. */
function Bill({
  description,
  amountMinor,
  line,
}: {
  description: string;
  amountMinor: number;
  line: string;
}): JSX.Element {
  return (
    <li className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1 border-b border-line py-1.5 last:border-b-0">
      <span className="text-sm font-semibold">{description}</span>
      <span className="money text-sm">{spentWords(amountMinor)}</span>
      <span className="w-full text-xs text-text-muted">{line}</span>
    </li>
  );
}

/** `DSH-R19`: the link to the Bills screen the panel's head carries, beside the count. */
export function SeeAllBills({ count }: { count: string | null }): JSX.Element {
  return (
    <>
      {count === null ? null : `${count} · `}
      <Link className="text-accent-text" to="/bills">
        {count === null ? "See all bills" : "See all"}
      </Link>
    </>
  );
}

export function UpcomingBills({
  panel,
  hasNoData,
  names,
}: {
  panel: PanelFacts;
  hasNoData: boolean;
  names: ReadonlyMap<string, string>;
}): JSX.Element {
  const figures = asUpcoming(panel);
  if (figures === null) {
    return <p className="m-0 text-sm text-text-muted">{nothingYetWords("bills")}</p>;
  }
  // `DSH-S20`, `DSH-S22`: with nothing due — a new household included, as the approved `empty.html`
  // draws it — the panel says so and still offers the Bills page.
  if (hasNoData || figures.bills.length === 0) {
    return (
      <div className="flex flex-col gap-2">
        <p className="m-0 text-sm text-text-muted">{NOTHING_DUE}</p>
        <p className="m-0 text-xs">
          <SeeAllBills count={null} />
        </p>
      </div>
    );
  }
  return (
    <ul className="m-0 list-none p-0">
      {figures.bills.map((one) => (
        <Bill
          key={one.occurrence_id}
          description={one.description}
          amountMinor={one.amount_minor}
          line={billWords(one.state_text, one.due_date, one.account_id, names)}
        />
      ))}
    </ul>
  );
}

/**
 * `DSH-R20`, `DSH-R10`: one category's row, with the mark where it is past the household's usual.
 *
 * The mark is one short line in muted text with an orange arrow, "▲ $50.00 more than usual": how
 * much more than usual so far, and nothing else, because the usual is what the months behind had
 * spent *by this day* (`INS-R17`) rather than a month's worth, and a per-cent of it read as a
 * second, harder figure. The arrow is the colour; the words carry the state on their own.
 */
function CategoryRow({
  row,
  excessMinor,
  muted = false,
}: {
  row: CategoryAmountFacts;
  excessMinor: number | null;
  muted?: boolean;
}): JSX.Element {
  return (
    <li
      className={`flex flex-wrap items-baseline justify-between gap-x-3 border-b border-line py-1.5 last:border-b-0 ${
        muted ? "text-text-muted" : ""
      }`}
    >
      <span className="text-sm">{row.name}</span>
      <span className="money text-sm">{spentWords(row.amount_minor)}</span>
      {excessMinor === null ? null : (
        <span className="w-full whitespace-nowrap text-xs text-text-muted">
          <span className="mr-1 text-alert" aria-hidden="true">
            ▲
          </span>
          {moreThanUsualWords(excessMinor)}
        </span>
      )}
    </li>
  );
}

export function Categories({ panel, hasNoData }: { panel: PanelFacts; hasNoData: boolean }): JSX.Element {
  const figures = asCategories(panel);
  if (figures === null || hasNoData) {
    return <p className="m-0 text-sm text-text-muted">{nothingYetWords("categories")}</p>;
  }
  const marks = new Map(panel.over_usual.map((one) => [one.category_id, one]));
  // `DSH-R20`, `DSH-S30`: a category with nothing spent this month is not listed.
  const rows = figures.spending.filter((one) => one.amount_minor !== 0);
  if (rows.length === 0 && figures.uncategorized_minor === 0) {
    return <p className="m-0 text-sm text-text-muted">{nothingYetWords("categories")}</p>;
  }
  return (
    <ul className="m-0 grid list-none grid-cols-1 items-start gap-x-6 p-0 md:grid-cols-2">
      {rows.map((row) => {
        const marked = marks.get(row.category_id);
        return (
          <CategoryRow
            key={row.category_id}
            row={row}
            excessMinor={marked === undefined ? null : marked.excess_minor}
          />
        );
      })}
      {/* `CAT-R33`: uncategorized spending keeps its row even at nought, because it is a state of the
          month's categorisation rather than a category with nothing in it. */}
      <CategoryRow
        row={{
          category_id: "uncategorized",
          name: "Uncategorized",
          amount_minor: figures.uncategorized_minor,
        }}
        excessMinor={null}
        muted
      />
    </ul>
  );
}

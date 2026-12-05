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
 * uncategorized spending as a row of its own rather than folded into a category (`CAT-R33`). A row
 * past the household's own usual carries the mark the approved screen draws, with its words as well
 * as its colour (`DSH-R10`) — and that mark is the one fact here a panel was *told*, since `INS-R17`
 * owns the rule.
 */
import type { JSX } from "react";
import { Link } from "react-router";

import type { CategoryAmountFacts, PanelFacts } from "../../lib/api/dashboard";
import { asCategories, asUpcoming } from "./figures";
import { magnitudeWords, money, NOTHING_DUE, nothingYetWords } from "./wording";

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
      <span className="money text-sm">{money(amountMinor)}</span>
      <span className="w-full text-xs text-text-muted">{line}</span>
    </li>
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
  if (figures === null || hasNoData) {
    return <p className="m-0 text-sm text-text-muted">{nothingYetWords("bills")}</p>;
  }
  if (figures.bills.length === 0) {
    return (
      <p className="m-0 text-sm text-text-muted">
        {`${NOTHING_DUE} No bill has been set up, so none falls due, and this panel says so rather than showing an empty box.`}
      </p>
    );
  }
  return (
    <div className="flex flex-col gap-2">
      <ul className="m-0 list-none p-0">
        {figures.bills.map((one) => (
          <Bill
            key={one.occurrence_id}
            description={one.description}
            amountMinor={one.amount_minor}
            line={[one.state_text, one.due_date, names.get(one.account_id ?? "")]
              .filter((held) => held !== undefined && held !== "")
              .join(" · ")}
          />
        ))}
      </ul>
      <p className="m-0 text-xs text-text-muted">
        {`${String(figures.bills.length)} due in the next 30 days · `}
        <Link className="text-accent-text" to="/bills">
          All bills
        </Link>
      </p>
    </div>
  );
}

/** `DSH-R20`, `DSH-R10`: one category's row, with the mark where it is past the household's usual. */
function CategoryRow({
  row,
  usualMinor,
  inWholePercent,
}: {
  row: CategoryAmountFacts;
  usualMinor: number | null;
  inWholePercent: number | null;
}): JSX.Element {
  return (
    <li className="flex flex-wrap items-baseline justify-between gap-x-3 border-b border-line py-1.5 last:border-b-0">
      <span className="text-sm">{row.name}</span>
      <span className="money text-sm">{money(row.amount_minor)}</span>
      {usualMinor === null ? null : (
        <span className="w-full text-xs text-alert">
          {/* The baseline as a reader says it — a size rather than money that moved, which is why it
              is drawn with no sign at all (`SPD-R08`'s sign belongs to an amount with a direction). */}
          {`over its usual (${magnitudeWords(usualMinor)} a month${
            inWholePercent === null ? "" : `, ${String(inWholePercent)}% above`
          })`}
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
  const rows = figures.spending;
  if (rows.length === 0 && figures.uncategorized_minor === 0) {
    return <p className="m-0 text-sm text-text-muted">{nothingYetWords("categories")}</p>;
  }
  return (
    <div className="flex flex-col gap-2">
      <ul className="m-0 grid list-none grid-cols-1 gap-x-6 p-0 md:grid-cols-2">
        {rows.map((row) => {
          const marked = marks.get(row.category_id);
          return (
            <CategoryRow
              key={row.category_id}
              row={row}
              usualMinor={marked === undefined ? null : marked.usual_minor}
              inWholePercent={marked === undefined ? null : marked.in_whole_percent}
            />
          );
        })}
        <CategoryRow
          row={{
            category_id: "uncategorized",
            name: "Uncategorized",
            amount_minor: figures.uncategorized_minor,
          }}
          usualMinor={null}
          inWholePercent={null}
        />
      </ul>
      <p className="m-0 text-xs text-text-muted">
        {`${String(figures.counted)} rows counted this month · uncategorized spending keeps a row of its own (CAT-R33).`}
      </p>
    </div>
  );
}

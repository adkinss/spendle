/**
 * One numbered step of a service's own page: its number, its title, and what it asks of the member.
 *
 * Both service pages draw their steps this way (`SYN-R55`): the SimpleFIN page's four, and PayPal's
 * three for each of its two ways (`PPL-R01`). The rule is one — a step is a number, a title and its
 * words — so it is drawn once, here, and a page that drew its own would be a second drawing of it.
 *
 * Every step stays visible, which is the approved drawings' own decision, stated beside the phase 3
 * sheet's `.steps` rule: the token, the call it makes and the accounts it reaches for are one decision,
 * so a member reads all of them before they paste anything. A step already behind them is marked with
 * the positive colour as well as its position (`SPD-R34`: never colour alone).
 */
import type { JSX, ReactNode } from "react";

export function Step({
  number,
  title,
  done = false,
  children,
}: {
  number: string;
  title: string;
  done?: boolean;
  children: ReactNode;
}): JSX.Element {
  return (
    <li className="grid grid-cols-[2rem_minmax(0,1fr)] items-start gap-4">
      <span
        aria-hidden="true"
        className={`grid h-8 w-8 place-items-center rounded-full border text-sm font-semibold tabular-nums ${
          done ? "border-positive text-positive" : "border-line-strong text-text"
        }`}
      >
        {number}
      </span>
      <div className="flex min-w-0 flex-col gap-2">
        <h2 className="m-0 text-base font-semibold">{title}</h2>
        {children}
      </div>
    </li>
  );
}

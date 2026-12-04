/**
 * An estimate drawn as the subtraction it is (`INS-R04`, decision 8).
 *
 * `INS-R04` requires an estimate to be **derived from the evidence rather than guessed**, and decision 8
 * of the approved folder draws it as the working rather than as a figure to take on trust: the sum of
 * the rows a finding rests on, minus the average of the months it is measured against, equals what the
 * answer itself labels an estimate. The **result is the answer's own** (`EstimateFacts.in_words`) and
 * the two operands are the rows' own arithmetic, so a screen never computes a saving and never prints
 * one without the word "estimate".
 *
 * Where a finding rests on rows with no months behind them — two bills, say — there is nothing to
 * subtract, and the working is the label alone rather than a subtraction invented to fill the space.
 */
import type { JSX } from "react";

export function Working({
  first,
  second,
  result,
}: {
  first: string | null;
  second: string | null;
  result: string;
}): JSX.Element {
  if (first === null || second === null) {
    return (
      <p className="m-0 text-lg font-semibold">
        <span className="money">{result}</span>
      </p>
    );
  }
  return (
    <p className="m-0 flex flex-wrap items-baseline gap-2 text-lg font-semibold">
      <span className="money">{first}</span>
      <span aria-hidden="true">−</span>
      <span className="money">{second}</span>
      <span aria-hidden="true">=</span>
      <span className="money">{result}</span>
    </p>
  );
}

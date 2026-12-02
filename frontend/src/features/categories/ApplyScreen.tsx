/**
 * Applying a rule to transactions that already exist: the report, the second confirmation, the
 * result and the undo. `docs/mocks/phase-04-categories/apply-to-existing.html` is the reference.
 *
 * `CAT-R20` makes this three steps on one screen and it makes the first two *requests*: the report is
 * the same call without `confirm`, so what a member weighs is what the API counted, and the act is
 * the call with it. `CAT-R21` makes the whole application one undo, addressed by the rule and the
 * application together, and `CAT-R22` makes the report say how many it skipped *for each reason* —
 * a row a member set and a row carrying a split are two figures, not one.
 *
 * The rows the report names carry the transaction ids the API answers with: the report is about how
 * many, and a screen that wanted a description and a date for each would be asking for facts that
 * answer does not hold (`CAT-R22`).
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type JSX } from "react";
import { Link, useNavigate, useParams } from "react-router";

import {
  type CategoryFacts,
  type RuleApplicationFacts,
  type SkippedFacts,
  applyRule,
  readCategories,
  readOneRule,
  undoApplication,
} from "../../lib/api/categories";
import { ApiError } from "../../lib/api/client";
import { Banner, Button, Note, Placeholder, Section } from "../../components/ui/primitives";
import { useViewer } from "../identity/useViewer";
import { RULES_PATH } from "./RulesScreen";
import { colorToken, skipWords } from "./wording";

const LINK_BUTTON =
  "rounded-md border border-line-strong px-4 py-2 text-sm font-semibold text-text";

function refusalOf(error: unknown): ApiError | null {
  return error instanceof ApiError ? error : null;
}

/** One figure of the report, drawn as the mock draws it: the label above, the figure below. */
function Figure({
  label,
  value,
  largest = false,
}: {
  label: string;
  value: string;
  largest?: boolean;
}): JSX.Element {
  return (
    <div className="flex flex-col gap-1 rounded-md border border-line bg-surface-high p-4">
      <span className="text-xs font-semibold uppercase tracking-wide text-text-muted">{label}</span>
      <span className={`money ${largest ? "text-3xl" : "text-xl"} font-semibold`}>{value}</span>
    </div>
  );
}

/** Why one matched row may not be changed: the reason's own words, and what it carries (`CAT-R22`). */
function SkippedRow({
  one,
  categories,
}: {
  one: SkippedFacts;
  categories: CategoryFacts[];
}): JSX.Element {
  const carried =
    one.category_id === null ? undefined : categories.find((c) => c.id === one.category_id);
  return (
    <tr>
      <td className="border-b border-line p-2">{one.transaction_id.slice(0, 8)}</td>
      <td className="border-b border-line p-2">
        {one.category_id === null ? (
          <span className="text-xs text-text-muted">a split: its parts carry the categories</span>
        ) : (
          <span className="flex items-center gap-2">
            {carried === undefined ? null : (
              <span
                aria-hidden="true"
                className="inline-block size-2.5 rounded-full"
                style={{ background: colorToken(carried.color) }}
              />
            )}
            <span>{carried?.name ?? one.category_id.slice(0, 8)}</span>
          </span>
        )}
      </td>
      <td className="border-b border-line p-2">{skipWords(one.reason)}</td>
    </tr>
  );
}

export function ApplyScreen(): JSX.Element {
  const { ruleId } = useParams();
  const client = useQueryClient();
  const navigate = useNavigate();
  const viewer = useViewer();

  const rule = useQuery({
    queryKey: ["category-rule", ruleId],
    queryFn: () => readOneRule(ruleId ?? ""),
  });
  const categories = useQuery({ queryKey: ["categories"], queryFn: readCategories });

  /**
   * `CAT-R20`: the report, which changes nothing.
   *
   * It is a *read*, so it is read once per rule and cached: the same call with `confirm` absent is
   * what the API answers, and asking again would return the same figures.
   */
  const report = useQuery({
    queryKey: ["rule-application", ruleId],
    queryFn: () => applyRule(ruleId ?? "", false).then((answer) => answer.application),
  });

  const [applied, setApplied] = useState<RuleApplicationFacts | null>(null);
  const [undone, setUndone] = useState<{ restored: number; applicationId: string } | null>(null);
  const [refused, setRefused] = useState<ApiError | null>(null);

  const confirm = useMutation({
    mutationFn: () => applyRule(ruleId ?? "", true),
    onSuccess: (answer) => {
      setApplied(answer.application);
      setRefused(null);
      void client.invalidateQueries();
    },
    onError: (error: unknown) => {
      setRefused(refusalOf(error));
    },
  });

  const undo = useMutation({
    mutationFn: (applicationId: string) => undoApplication(ruleId ?? "", applicationId),
    onSuccess: (answer) => {
      setUndone({ restored: answer.restored, applicationId: answer.application_id });
      void client.invalidateQueries();
    },
    onError: (error: unknown) => {
      setRefused(refusalOf(error));
    },
  });

  const failed =
    refused ?? (report.error instanceof ApiError ? report.error : null);
  if (failed !== null && applied === null) {
    // `CAT-R19`, `CAT-S20`: the refusal happens before anything is counted or changed, and the role
    // is what is missing — so a Viewer's attempt is refused by the API and said in its words.
    return (
      <div className="flex flex-col gap-6">
        <h1 className="m-0 text-2xl font-semibold">Apply a rule to existing transactions</h1>
        <Banner
          title={failed.status === 403 ? "This is a Member's act" : "The report could not be read"}
          tone="alert"
        >
          {failed.message}
        </Banner>
        <div>
          <Link className={LINK_BUTTON} to={RULES_PATH}>
            Back to the rules
          </Link>
        </div>
      </div>
    );
  }

  if (viewer.isPending || rule.isPending || report.isPending || report.data === undefined) {
    return (
      <Section>
        <span className="sr-only">Reading what this rule would change</span>
        <div className="skeleton h-40" aria-hidden="true" />
      </Section>
    );
  }

  const shown = applied ?? report.data;
  const categoryId = rule.data?.rule.category_id ?? "";
  const carriedBy = (categories.data?.categories ?? []).find((one) => one.id === categoryId);
  const skippedCount = shown.skipped_a_member_set + shown.skipped_a_split;

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        <h1 className="m-0 text-2xl font-semibold">
          {`Apply this rule to existing transactions`}
        </h1>
        <p className="mt-1 text-sm text-text-muted">
          A rule applies to new transactions by itself. This is the second act: giving it to the ones
          already stored, with the count in front of you first (CAT-R20).
        </p>
      </div>

      {shown.changed === 0 ? (
        <Section>
          <Placeholder title="Nothing to apply">
            <p>
              Every transaction this rule matches either already carries its category or carries one
              a member set. The rule still runs on transactions created from now on.
            </p>
          </Placeholder>
          <div className="mt-4">
            <Link className={LINK_BUTTON} to={RULES_PATH}>
              Back to the rules
            </Link>
          </div>
        </Section>
      ) : (
        <Section>
          <h2 className="mt-0 mb-4 text-lg font-semibold">The report, which changes nothing</h2>
          <p className="mt-0 text-sm text-text-muted">
            This is the answer to the first request. Nothing has been written yet, and asking again
            would return the same figures.
          </p>
          <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-3">
            <Figure label="Would change" value={String(shown.changed)} largest />
            <Figure
              label="Skipped, a member set the category"
              value={String(shown.skipped_a_member_set)}
            />
            <Figure label="Skipped, it carries a split" value={String(shown.skipped_a_split)} />
            <Figure
              label={`Already carrying ${carriedBy?.name ?? categoryId.slice(0, 8)}`}
              value={String(shown.already_carried.length)}
            />
            <Figure label="Accounts it looked at" value={String(shown.accounts_looked_at)} />
          </div>
          <p className="mt-4 mb-0 text-xs text-text-muted">
            {`The ${String(skippedCount)} are skipped for two reasons, and the report says how many for each (CAT-R22): `}
            {`${String(shown.skipped_a_member_set)} carry a category a member chose by hand, which a rule never overwrites (CAT-R17), and `}
            {`${String(shown.skipped_a_split)} carry a split, whose value is in its parts and which takes no whole category (ACC-R31, ACC-R33). `}
            {`The ${String(shown.accounts_looked_at)} accounts are the ones you may read: the application counts and changes nothing you may not see (CAT-R23, ACC-R11).`}
          </p>
        </Section>
      )}

      {shown.changed === 0 || applied !== null ? null : (
        <Section>
          <h2 className="mt-0 mb-2 text-lg font-semibold">
            The confirmation, which is the second request
          </h2>
          <Note>
            {`Applying is one act over ${String(shown.changed)} transactions, recorded in the audit trail with the rule and the count (CAT-R20).`}
          </Note>
          <div className="mt-4 flex flex-wrap gap-2">
            <Button onClick={() => confirm.mutate()} disabled={confirm.isPending}>
              {`Apply to ${String(shown.changed)} transactions`}
            </Button>
            <Button variant="quiet" onClick={() => void navigate(RULES_PATH)}>
              Cancel
            </Button>
          </div>
          <p className="mt-3 mb-0 text-xs text-text-muted">
            {`The whole application can be undone as one act afterwards, restoring the category every one of the ${String(shown.changed)} had before (CAT-R21).`}
          </p>
        </Section>
      )}

      {applied === null ? null : (
        <Section>
          <h2 className="mt-0 mb-4 text-lg font-semibold">The result, and the undo</h2>
          <p className="mt-0 text-sm text-text-muted">
            {`After the second request: ${String(applied.changed)} transactions now carry ${carriedBy?.name ?? applied.category_id.slice(0, 8)}, `}
            {`${String(skippedCount)} were skipped, and the audit trail holds one record naming the rule, the count and you.`}
          </p>
          <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
            <Figure label="Changed" value={String(applied.changed)} largest />
            <Figure label="Skipped" value={String(skippedCount)} />
          </div>
          <div className="mt-4 flex flex-wrap gap-2">
            <Button
              onClick={() => undo.mutate(applied.application_id ?? "")}
              disabled={undo.isPending || undone !== null}
            >
              Undo this application
            </Button>
            <Link className={LINK_BUTTON} to="/transactions">
              See the transactions
            </Link>
          </div>
          <p className="mt-3 mb-0 text-xs text-text-muted">
            {`The ${String(skippedCount)} the rule matched are unchanged, for the two reasons the report named: `}
            {`${String(applied.skipped_a_member_set)} carry a category a member set, and ${String(applied.skipped_a_split)} carry a split (CAT-R22, CAT-S18).`}
          </p>
          {undone === null ? null : (
            <div className="mt-4">
              <Banner title={`${String(undone.restored)} transactions restored`}>
                {`Application ${undone.applicationId}: every category the application changed is back as it was, and `}
                {`the ${String(skippedCount)} the report skipped were never part of the application, so the undo cannot move them (CAT-R21, CAT-R22).`}
              </Banner>
            </div>
          )}
        </Section>
      )}

      {shown.skipped.length === 0 ? null : (
        <Section>
          <h2 className="mt-0 mb-2 text-lg font-semibold">{`The ${String(shown.skipped.length)} it would skip`}</h2>
          <Note>Named, so the count is checkable rather than trusted (CAT-R22).</Note>
          <table className="mt-4 w-full min-w-[32rem] border-collapse text-sm">
            <thead>
              <tr className="text-left text-text-muted">
                {["Transaction", "Carries", "Because"].map((heading) => (
                  <th scope="col" className="border-b border-line p-2" key={heading}>
                    {heading}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {shown.skipped.map((one) => (
                <SkippedRow one={one} categories={categories.data?.categories ?? []} />
              ))}
            </tbody>
          </table>
          <p className="mt-3 mb-0 text-xs text-text-muted">
            A skipped row is left exactly as it is, for one of two reasons (CAT-R22): the category a
            member chose is not a value this act may improve on (CAT-R17), and a split row&apos;s value
            is in its parts, so it takes no whole category (ACC-R31, ACC-R33).
          </p>
        </Section>
      )}

      {refused === null ? null : <Banner title={refused.message} tone="alert" />}
    </div>
  );
}

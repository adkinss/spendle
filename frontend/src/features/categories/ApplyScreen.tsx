/**
 * Applying a rule to transactions that already exist: the report, the second confirmation, the
 * result and the undo. `docs/mocks/phase-04-categories/apply-to-existing.html` is the reference, and
 * `docs/mocks/phase-16-tags/apply-with-tags.html` is the same screen once a tag can stand in the way.
 *
 * `CAT-R20` makes this three steps on one screen and it makes the first two *requests*: the report is
 * the same call without `confirm`, so what a member weighs is what the API counted, and the act is
 * the call with it. `CAT-R21` makes the whole application one undo, addressed by the rule and the
 * application together, and `CAT-R22` makes the report say how many it skipped *for each reason* —
 * a row a member set, a row carrying a split and, since slice 16.6, a row carrying a tag tied to
 * another category (`TAG-R19`) are three figures, not one.
 *
 * The figures are the whole of what the screen says about the rows: a table of skipped transaction
 * ids was drawn until slice 15.4 and removed, because the counts above it already say why and an
 * internal id tells a member nothing (`docs/amendments/000-vision-plain-words-second-pass.md`
 * section 5.13).
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type JSX } from "react";
import { Link, useNavigate, useParams } from "react-router";

import {
  type RuleApplicationFacts,
  applyRule,
  readCategories,
  readOneRule,
  undoApplication,
} from "../../lib/api/categories";
import { ApiError } from "../../lib/api/client";
import { Banner, Button, Placeholder, Section } from "../../components/ui/primitives";
import { useViewer } from "../identity/useViewer";
import { RULES_PATH } from "./RulesScreen";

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
        <h1 className="m-0 text-2xl font-semibold">Apply this rule to past transactions</h1>
        <Banner
          title={
            failed.status === 403
              ? "Only Members and Owners can do this"
              : "Couldn't load what would change."
          }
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
  // `CAT-R22`: every reason the report named, added up — the sentence under the figures and the
  // count the undo's banner speaks of are one figure, so they cannot disagree.
  const skippedCount =
    shown.skipped_a_member_set +
    shown.skipped_a_split +
    shown.skipped_a_tag_of_another_category;

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        <h1 className="m-0 text-2xl font-semibold">
          {`Apply this rule to past transactions`}
        </h1>
        <p className="mt-1 text-sm text-text-muted">Check what will change, then apply.</p>
      </div>

      {shown.changed === 0 ? (
        <Section>
          <Placeholder title="Nothing to apply">
            <p>Every matching transaction already has this category.</p>
          </Placeholder>
          <div className="mt-4">
            <Link className={LINK_BUTTON} to={RULES_PATH}>
              Back to the rules
            </Link>
          </div>
        </Section>
      ) : (
        <Section>
          <h2 className="mt-0 mb-4 text-lg font-semibold">What will change</h2>
          <p className="mt-0 text-sm text-text-muted">Nothing has changed yet.</p>
          <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-3">
            <Figure label="Will change" value={String(shown.changed)} largest />
            <Figure label="Skipped — set by hand" value={String(shown.skipped_a_member_set)} />
            <Figure label="Skipped — split" value={String(shown.skipped_a_split)} />
            <Figure
              label="Skipped — another category's tag"
              value={String(shown.skipped_a_tag_of_another_category)}
            />
            <Figure
              label={`Already ${carriedBy?.name ?? categoryId.slice(0, 8)}`}
              value={String(shown.already_carried.length)}
            />
            <Figure label="Accounts checked" value={String(shown.accounts_looked_at)} />
          </div>
          <p className="mt-4 mb-0 text-xs text-text-muted">
            {`The rule skips ${String(skippedCount)}: `}
            {`${String(shown.skipped_a_member_set)} have a category you set yourself, `}
            {`${String(shown.skipped_a_split)} are split transactions, and `}
            {`${String(shown.skipped_a_tag_of_another_category)} carry a tag of another category.`}
          </p>
        </Section>
      )}

      {shown.changed === 0 || applied !== null ? null : (
        <Section>
          <h2 className="mt-0 mb-2 text-lg font-semibold">The confirmation</h2>
          <div className="mt-4 flex flex-wrap gap-2">
            <Button onClick={() => confirm.mutate()} disabled={confirm.isPending}>
              {`Apply to ${String(shown.changed)} transactions`}
            </Button>
            <Button variant="quiet" onClick={() => void navigate(RULES_PATH)}>
              Cancel
            </Button>
          </div>
          <p className="mt-3 mb-0 text-xs text-text-muted">You can undo this straight after.</p>
        </Section>
      )}

      {applied === null ? null : (
        <Section>
          <h2 className="mt-0 mb-4 text-lg font-semibold">Done</h2>
          <p className="mt-0 text-sm text-text-muted">
            {`${String(applied.changed)} transactions now have ${carriedBy?.name ?? applied.category_id.slice(0, 8)}. `}
            {`${String(skippedCount)} were skipped.`}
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
              Undo
            </Button>
            <Link className={LINK_BUTTON} to="/transactions">
              See the transactions
            </Link>
          </div>
          <p className="mt-3 mb-0 text-xs text-text-muted">
            {`The ${String(skippedCount)} the rule matched are unchanged, for the three reasons the report named: `}
            {`${String(applied.skipped_a_member_set)} carry a category a member set, `}
            {`${String(applied.skipped_a_split)} carry a split, and `}
            {`${String(applied.skipped_a_tag_of_another_category)} carry a tag of another category.`}
          </p>
          {undone === null ? null : (
            <div className="mt-4">
              <Banner title={`${String(undone.restored)} transactions restored`}>
                Undo puts every category back the way it was. The{" "}
                {`${String(skippedCount)} the report skipped were never part of the application, so the undo cannot move them.`}
              </Banner>
            </div>
          )}
        </Section>
      )}

      {refused === null ? null : <Banner title={refused.message} tone="alert" />}
    </div>
  );
}

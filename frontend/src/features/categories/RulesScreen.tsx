/**
 * Settings → Categories → Rules: the rules in the order they are tried in, and the acts on them.
 *
 * `docs/mocks/phase-04-categories/rules.html` is the reference, and two of its decisions are here.
 * The priority is the *first* column, because the order is the whole of `CAT-R15`: lowest first, the
 * first match wins, and the remaining rules are never evaluated for that transaction. And a paused
 * rule stays visible with a Resume control rather than being hidden, because pausing is reversible
 * and what it matched before it was paused keeps its category (`CAT-S21`).
 *
 * An account crosses as its id and a screen may not know the name of one (`CAT-R13`, and decision 9
 * of the phase 2 mock sheet), so this screen reads the accounts it may see and falls back to the id —
 * shown rather than hidden, the same way the transaction list draws a category it does not know.
 *
 * The row's acts are drawn by `docs/mocks/phase-20-confirmations-and-icon-acts/rules.html`: Edit is the
 * pencil, Delete the trashcan, and Pause and Resume are one control wearing the pause or the play of the
 * rule's own state (`CAT-R19`). Each icon carries its words as its accessible name and as its tooltip
 * (`SPD-R37`). *Apply to past transactions* keeps its words, because its own sentence is longer than a
 * glyph can carry, and it stands right-most of the row's acts.
 *
 * **Deleting a rule asks first (`CAT-R43`).** The trashcan sends nothing: it opens the confirmation
 * `docs/mocks/phase-20-confirmations-and-icon-acts/confirmations-settings.html` draws, which names the
 * rule by what it matches and the category it gives, and says that the categories it already gave stay
 * as they are. The act is the confirmation's own press, and one press is enough rather than a typed
 * word, by the user's answer of 2026-12-12: *"The delete rule just needs a confirmation box for them to
 * confirm deletion. We do not need to type 'Delete the rule' as part of the confirmation."* A cancelled
 * confirmation sends nothing. The same dialog, with the same words, stands on the rule's own page
 * (`RuleEditorScreen`), because it is one act offered in two places.
 *
 * A refusal follows the act that was refused. The delete's refusal is drawn inside the confirmation,
 * where the act was asked, so a member reads why without losing the rule they were looking at; a pause
 * removes nothing and has no confirmation to hold one, so its refusal stands beside the list, where it
 * always has.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type JSX } from "react";
import { Link, useNavigate } from "react-router";

import { readAccounts } from "../../lib/api/accounts";
import {
  deleteRule,
  readCategories,
  readRules,
  setRuleState,
  type RuleFacts,
} from "../../lib/api/categories";
import { ApiError } from "../../lib/api/client";
import {
  Banner,
  Button,
  IconButton,
  Note,
  Pill,
  Placeholder,
  Section,
  Totals,
  TotalsItem,
} from "../../components/ui/primitives";
import { PauseGlyph, PencilGlyph, PlayGlyph, TrashGlyph } from "../../app/icons";
import { moment } from "../accounts/wording";
import { ConfirmDialog } from "../accounts/ConfirmDialog";
import { useViewer } from "../identity/useViewer";
import { colorToken, conditionWords, kindWords, stateWords } from "./wording";

const LINK_BUTTON =
  "rounded-md border border-line-strong px-4 py-2 text-sm font-semibold text-text";

/** Where a rule is made, edited and applied from, so the addresses live in one place. */
export const RULES_PATH = "/settings/categories/rules";

function refusalOf(error: unknown): ApiError | null {
  return error instanceof ApiError ? error : null;
}

export function RulesScreen(): JSX.Element {
  const client = useQueryClient();
  const viewer = useViewer();
  const navigate = useNavigate();
  const currency = viewer.data?.household.currency ?? "USD";
  const mayWrite = viewer.data !== undefined && viewer.data.member.role !== "VIEWER";

  const rules = useQuery({ queryKey: ["category-rules"], queryFn: readRules });
  const categories = useQuery({ queryKey: ["categories"], queryFn: readCategories });
  const accounts = useQuery({ queryKey: ["accounts"], queryFn: () => readAccounts() });
  // Two refusals, because two acts are refused in two places: a pause's sentence stands beside the
  // list, and a delete's stands inside the confirmation that asked for it (`CAT-R43`).
  const [refused, setRefused] = useState<ApiError | null>(null);
  const [deleteRefused, setDeleteRefused] = useState<ApiError | null>(null);
  const [deleting, setDeleting] = useState<RuleFacts | null>(null);

  const afterWriting = (): void => {
    setRefused(null);
    void client.invalidateQueries();
  };
  const move = useMutation({
    mutationFn: (change: { id: string; state: "ACTIVE" | "PAUSED" }) =>
      setRuleState(change.id, change.state),
    onSuccess: afterWriting,
    onError: (error: unknown) => {
      setRefused(refusalOf(error));
    },
  });
  const remove = useMutation({
    mutationFn: (ruleId: string) => deleteRule(ruleId),
    onSuccess: () => {
      // The rule left the list, so the confirmation has nothing left to ask about.
      setDeleteRefused(null);
      setDeleting(null);
      afterWriting();
    },
    onError: (error: unknown) => {
      // The confirmation stays open with the refusal in it, so a member reads why and can cancel.
      setDeleteRefused(refusalOf(error));
    },
  });

  if (rules.isPending || categories.isPending || viewer.isPending) {
    return (
      <Section>
        <span className="sr-only">Loading the rules</span>
        <div className="skeleton h-40" aria-hidden="true" />
      </Section>
    );
  }

  const unreadable = rules.error instanceof ApiError ? rules.error.message : null;
  if (unreadable !== null) {
    return (
      <div className="flex flex-col gap-6">
        <h1 className="m-0 text-2xl font-semibold">Rules</h1>
        {/* A failed read is one short banner (`docs/amendments/000-vision-plain-words-second-pass.md`
            section 2): the server's own sentence says nothing a member can act on. */}
        <Banner title="Couldn't load rules." tone="alert" />
        <div>
          <Button onClick={() => void rules.refetch()}>Try again</Button>
        </div>
      </div>
    );
  }

  // The lists are read with a fallback rather than an assertion, the way the accounts screen reads
  // its own: an answer that has not arrived is an empty list, and the loading state above has
  // already been returned for.
  const held = rules.data?.rules ?? [];
  const heldCategories = categories.data?.categories ?? [];
  const byCategory = new Map(heldCategories.map((one) => [one.id, one]));
  const accountNames = new Map((accounts.data?.accounts ?? []).map((one) => [one.id, one.name]));
  const accountName = (accountId: string): string =>
    accountNames.get(accountId) ?? accountId.slice(0, 8);
  // What the confirmation says the rule gives, in the drawing's own words. A category the screen
  // cannot name is drawn as its id, the same way the table draws one (`CAT-R13`).
  const givesWords = (rule: RuleFacts): string => {
    const category = byCategory.get(rule.category_id);
    return `Gives ${category?.name ?? rule.category_id.slice(0, 8)} · order ${String(rule.priority)}`;
  };
  const active = held.filter((one) => one.state === "ACTIVE").length;
  const namedCategories = new Set(held.map((one) => one.category_id));
  const unnamed = heldCategories.filter((one) => !namedCategories.has(one.id)).length;

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        <h1 className="m-0 text-2xl font-semibold">Rules</h1>
        <p className="mt-1 text-sm text-text-muted">
          Rules give new transactions a category automatically.
        </p>
        {mayWrite ? (
          <div className="mt-4 flex flex-wrap gap-2">
            <Button onClick={() => void navigate(`${RULES_PATH}/new`)}>New rule</Button>
            <Link className={LINK_BUTTON} to="/transactions/review">
              Make one from a transaction
            </Link>
          </div>
        ) : null}
      </div>

      <Section>
        <Totals>
          <TotalsItem label="Rules" value={String(held.length)} />
          <TotalsItem label="Active" value={String(active)} />
          <TotalsItem label="Paused" value={String(held.length - active)} />
          <TotalsItem
            label="Categories without a rule"
            value={`${String(unnamed)} of ${String(heldCategories.length)}`}
          />
        </Totals>
        <Note>
          Lower numbers run first and the first match wins. A rule never changes a category you set
          yourself.
        </Note>
      </Section>

      {refused === null ? null : <Banner title={refused.message} tone="alert" />}

      {held.length === 0 ? (
        <Section>
          <Placeholder title="Nothing here yet">
            <p>
              Transactions wait in Transactions to review until a rule or a person gives them a
              category.
            </p>
          </Placeholder>
          {mayWrite ? (
            <div className="mt-4 flex flex-wrap gap-2">
              <Button onClick={() => void navigate(`${RULES_PATH}/new`)}>Create a rule</Button>
              <Link className={LINK_BUTTON} to="/transactions/review">
                Make one from a transaction
              </Link>
            </div>
          ) : null}
        </Section>
      ) : (
        <Section>
          <h2 className="mt-0 mb-4 text-lg font-semibold">The order they are tried in</h2>
          <table className="w-full min-w-[48rem] border-collapse text-sm">
            <thead>
              <tr className="text-left text-text-muted">
                {/* Decisions 6 and 7 of `docs/mocks/phase-17-filters-and-tables/README.md`: *Matches*
                    holds the longest words of a rule, so it takes the width the other columns leave,
                    and the *Actions* column is exactly as wide as its own presses, stands at the
                    table's right edge and holds no space after the last of them. The order stays the
                    first column, which is the whole of `CAT-R15`. */}
                <th scope="col" className="border-b border-line p-2">
                  Order
                </th>
                <th scope="col" className="w-full border-b border-line p-2">
                  Matches
                </th>
                <th scope="col" className="border-b border-line p-2">
                  Category
                </th>
                <th scope="col" className="border-b border-line p-2">
                  Status
                </th>
                <th scope="col" className="border-b border-line whitespace-nowrap p-2 pr-0">
                  Actions
                </th>
              </tr>
            </thead>
            <tbody>
              {held.map((rule) => (
                <tr key={rule.id}>
                  <td className="border-b border-line p-2">
                    <span className="money">{String(rule.priority)}</span>
                  </td>
                  <td className="border-b border-line p-2">
                    <ul className="m-0 list-none p-0">
                      {conditionWords(rule, currency, accountName).map((line, index) => (
                        <li key={line}>
                          {index === 0 ? null : <span className="text-text-muted">and </span>}
                          <span>{line}</span>
                        </li>
                      ))}
                    </ul>
                    <span className="block text-xs text-text-muted">
                      {rule.state === "PAUSED"
                        ? "Paused, so it is skipped while it stays paused."
                        : `Made ${moment(rule.created_at, viewer.data?.time_zone ?? "UTC")}.`}
                    </span>
                  </td>
                  <td className="border-b border-line p-2">
                    {(() => {
                      const category = byCategory.get(rule.category_id);
                      return category === undefined ? (
                        <span className="text-text-muted">{rule.category_id.slice(0, 8)}</span>
                      ) : (
                        <span className="flex items-center gap-2">
                          <span
                            aria-hidden="true"
                            className="inline-block size-2.5 rounded-full"
                            style={{ background: colorToken(category.color) }}
                          />
                          <span>{category.name}</span>
                          <Pill>{kindWords(category.kind)}</Pill>
                        </span>
                      );
                    })()}
                  </td>
                  <td className="border-b border-line p-2">
                    <Pill>{stateWords(rule.state)}</Pill>
                  </td>
                  <td className="border-b border-line whitespace-nowrap p-2 pr-0">
                    {mayWrite ? (
                      <span className="flex flex-nowrap items-center gap-2">
                        <span className="flex flex-nowrap gap-2">
                          <IconButton
                            label="Edit"
                            onClick={() => void navigate(`${RULES_PATH}/${rule.id}`)}
                          >
                            <PencilGlyph />
                          </IconButton>
                          <IconButton
                            label={rule.state === "ACTIVE" ? "Pause" : "Resume"}
                            onClick={() =>
                              move.mutate({
                                id: rule.id,
                                state: rule.state === "ACTIVE" ? "PAUSED" : "ACTIVE",
                              })
                            }
                          >
                            {rule.state === "ACTIVE" ? <PauseGlyph /> : <PlayGlyph />}
                          </IconButton>
                          <IconButton
                            label="Delete"
                            onClick={() => {
                              setDeleteRefused(null);
                              setDeleting(rule);
                            }}
                          >
                            <TrashGlyph />
                          </IconButton>
                        </span>
                        <Button
                          variant="quiet"
                          onClick={() => void navigate(`${RULES_PATH}/${rule.id}/apply`)}
                        >
                          Apply to past transactions
                        </Button>
                      </span>
                    ) : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <Note>
            Every condition must match. Matching ignores case and punctuation.
          </Note>
        </Section>
      )}

      {/* `CAT-R43`: the trashcan sends nothing, and this dialog's own press is the act. The rule is
          named by what it matches and the category it gives, so a member who has read the wrong row of
          a long table sees it before they press. Nothing is typed, by the user's answer of 2026-12-12,
          and the words are the drawing's own
          (`docs/mocks/phase-20-confirmations-and-icon-acts/confirmations-settings.html`). */}
      {deleting === null ? null : (
        <ConfirmDialog
          title="Delete this rule?"
          body="The rule stops matching new transactions. The categories it already gave stay as they are, and the transactions that carry them keep them."
          summary={
            <div className="mt-4 rounded-md border border-line bg-surface-high px-4 py-3 text-sm">
              <span className="mb-2 block text-text-muted">The rule</span>
              <ul className="m-0 list-none p-0">
                {conditionWords(deleting, currency, accountName).map((line, index) => (
                  <li key={line}>
                    {index === 0 ? null : <span className="text-text-muted">and </span>}
                    {line}
                  </li>
                ))}
              </ul>
              <span className="mt-1 block text-xs text-text-muted">{givesWords(deleting)}</span>
            </div>
          }
          confirmLabel="Delete the rule"
          confirmSkin="danger"
          refusal={deleteRefused?.message ?? null}
          pending={remove.isPending}
          onCancel={() => {
            setDeleting(null);
            setDeleteRefused(null);
          }}
          onConfirm={() => remove.mutate(deleting.id)}
        />
      )}

      {!mayWrite ? (
        <Section>
          <Banner title="View only.">You can read the list, and not change it.</Banner>
        </Section>
      ) : null}
    </div>
  );
}

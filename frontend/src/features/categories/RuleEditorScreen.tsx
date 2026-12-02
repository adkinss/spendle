/**
 * One rule: its category, its priority, its conditions, what a comparison is made against, and the
 * acts on it. `docs/mocks/phase-04-categories/rule-editor.html` is the reference.
 *
 * Three of the mock's decisions are here. The conditions are a *list of fields* rather than a
 * sentence typed into a box, because `CAT-R13` names four tests and each is drawn as the test it is —
 * which is also what lets a refusal name the half that is missing (`RuleTestIsIncomplete`). The
 * comparison is *shown*: `CAT-R14` compares a normalized form and never rewrites the stored
 * description, so the member sees `Whole Foods, Mkt` become `whole foods mkt` rather than being told
 * so. And saving is not applying: giving the rule to transactions that already exist is a second act
 * with its own report and its own confirmation (`CAT-R20`), so this screen offers the way there and
 * does nothing of it itself.
 *
 * `CAT-R19`'s "change" is what this screen *is*: the same conditions, category and priority the
 * create fixes, saved under the id the rule always had, with the rule's own row left out of the
 * priority comparison so a member can save a rule without renaming its priority.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent, type JSX } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { readAccounts } from "../../lib/api/accounts";
import {
  type CategoryFacts,
  type RuleFacts,
  type RuleSubmission,
  type RuleTest,
  createRule,
  deleteRule,
  editRule,
  readCategories,
  readOneRule,
  readRules,
  setRuleState,
} from "../../lib/api/categories";
import { ApiError } from "../../lib/api/client";
import {
  Banner,
  Button,
  Field,
  Note,
  Pill,
  Section,
  inputClass,
} from "../../components/ui/primitives";
import { useViewer } from "../identity/useViewer";
import { RULES_PATH } from "./RulesScreen";
import { amountText, kindWords, minorUnitsOf, normalize, stateWords } from "./wording";

const LINK_BUTTON =
  "rounded-md border border-line-strong px-4 py-2 text-sm font-semibold text-text";

/** The four kinds of condition `CAT-R13` names, which is what the add controls add. */
type ConditionKind = "description" | "payee" | "amount" | "account";

/** One condition as the member is editing it: the fields of one kind, and never two kinds at once. */
type Condition = {
  key: string;
  kind: ConditionKind;
  test: RuleTest;
  value: string;
  min: string;
  max: string;
};

const A_DESCRIPTION: Omit<Condition, "key" | "kind"> = {
  test: "CONTAINS",
  value: "",
  min: "",
  max: "",
};

function refusalOf(error: unknown): ApiError | null {
  return error instanceof ApiError ? error : null;
}

/** The conditions a stored rule already holds, as the fields they are edited in (`CAT-R13`). */
function conditionsOf(rule: RuleFacts): Condition[] {
  const held: Condition[] = [];
  if (rule.description_test !== null || rule.description_value !== null) {
    held.push({
      key: "description",
      kind: "description",
      test: rule.description_test ?? "CONTAINS",
      value: rule.description_value ?? "",
      min: "",
      max: "",
    });
  }
  if (rule.payee_test !== null || rule.payee_value !== null) {
    held.push({
      key: "payee",
      kind: "payee",
      test: rule.payee_test ?? "CONTAINS",
      value: rule.payee_value ?? "",
      min: "",
      max: "",
    });
  }
  if (rule.amount_min_minor !== null || rule.amount_max_minor !== null) {
    held.push({
      key: "amount",
      kind: "amount",
      test: "CONTAINS",
      value: "",
      min: amountText(rule.amount_min_minor),
      max: amountText(rule.amount_max_minor),
    });
  }
  if (rule.account_id !== null) {
    held.push({
      key: "account",
      kind: "account",
      test: "CONTAINS",
      value: rule.account_id,
      min: "",
      max: "",
    });
  }
  return held;
}

/**
 * One condition, drawn as the fields of the kind it is.
 *
 * A description or a payee is a test and the text it compares (`CAT-R13`); an amount range is a
 * minimum and a maximum, either of which may be left out; an account is one account. The number in
 * every label is the condition's place in the list, so a refusal from the API can be read against
 * the field it came from.
 */
function ConditionRow({
  condition,
  number,
  accounts,
  onChange,
  onRemove,
}: {
  condition: Condition;
  number: number;
  accounts: { id: string; name: string }[];
  onChange: (condition: Condition) => void;
  onRemove: () => void;
}): JSX.Element {
  return (
    <div className="flex flex-wrap items-end gap-3 rounded-md border border-line p-3">
      <Field label="Test" htmlFor={`test-${condition.key}`}>
        <span className="text-sm font-semibold">{TEST_WORDS_NAME[condition.kind]}</span>
      </Field>
      {condition.kind === "amount" ? (
        <>
          <Field label="Operator" htmlFor={`operator-${condition.key}`}>
            <span className="text-sm">Between</span>
          </Field>
          <Field label={`Minimum of condition ${String(number)}`} htmlFor={`min-${condition.key}`}>
            <input
              className={inputClass()}
              id={`min-${condition.key}`}
              value={condition.min}
              onChange={(event) => onChange({ ...condition, min: event.target.value })}
            />
          </Field>
          <Field label={`Maximum of condition ${String(number)}`} htmlFor={`max-${condition.key}`}>
            <input
              className={inputClass()}
              id={`max-${condition.key}`}
              value={condition.max}
              onChange={(event) => onChange({ ...condition, max: event.target.value })}
            />
          </Field>
        </>
      ) : (
        <>
          {condition.kind === "account" ? (
            <Field label="Operator" htmlFor={`operator-${condition.key}`}>
              <span className="text-sm">Is</span>
            </Field>
          ) : (
            <Field label="Operator" htmlFor={`operator-${condition.key}`}>
              <select
                className={inputClass()}
                id={`operator-${condition.key}`}
                aria-label={`Operator of condition ${String(number)}`}
                value={condition.test}
                onChange={(event) =>
                  onChange({ ...condition, test: event.target.value as RuleTest })
                }
              >
                <option value="CONTAINS">Contains</option>
                <option value="STARTS_WITH">Starts with</option>
                <option value="EQUALS">Equals</option>
              </select>
            </Field>
          )}
          <Field
            label={
              condition.kind === "account"
                ? `Account of condition ${String(number)}`
                : `Value of condition ${String(number)}`
            }
            htmlFor={`value-${condition.key}`}
          >
            {condition.kind === "account" && accounts.length > 0 ? (
              <select
                className={inputClass()}
                id={`value-${condition.key}`}
                value={condition.value}
                onChange={(event) => onChange({ ...condition, value: event.target.value })}
              >
                <option value="">Choose an account…</option>
                {accounts.map((account) => (
                  <option key={account.id} value={account.id}>
                    {account.name}
                  </option>
                ))}
              </select>
            ) : (
              <input
                className={inputClass()}
                id={`value-${condition.key}`}
                value={condition.value}
                onChange={(event) => onChange({ ...condition, value: event.target.value })}
              />
            )}
          </Field>
        </>
      )}
      <Button variant="quiet" onClick={onRemove}>
        {`Remove condition ${String(number)}`}
      </Button>
    </div>
  );
}

/** `CAT-R13`: the four kinds of condition, named as the tests they are. */
const TEST_WORDS_NAME: Record<ConditionKind, string> = {
  description: "Description",
  payee: "Payee",
  amount: "Amount",
  account: "Account",
};

export function RuleEditorScreen(): JSX.Element {
  const { ruleId } = useParams();
  const client = useQueryClient();
  const navigate = useNavigate();
  const viewer = useViewer();
  const creating = ruleId === undefined;
  const mayWrite = viewer.data !== undefined && viewer.data.member.role !== "VIEWER";

  const rules = useQuery({ queryKey: ["category-rules"], queryFn: readRules });
  const categories = useQuery({ queryKey: ["categories"], queryFn: readCategories });
  const accounts = useQuery({ queryKey: ["accounts"], queryFn: () => readAccounts() });
  const held = useQuery({
    queryKey: ["category-rule", ruleId],
    queryFn: () => readOneRule(ruleId ?? ""),
    enabled: !creating,
  });

  const [categoryId, setCategoryId] = useState<string | null>(null);
  const [priority, setPriority] = useState<string>("");
  const [conditions, setConditions] = useState<Condition[] | null>(null);
  const [refused, setRefused] = useState<ApiError | null>(null);
  const [amountRefused, setAmountRefused] = useState<string | null>(null);

  // The rule's own facts are what the fields start on, and they are read once: a member who is
  // typing is never overruled by a query that answers again.
  const rule = held.data?.rule;
  if (rule !== undefined && conditions === null) {
    setConditions(conditionsOf(rule));
    setCategoryId(rule.category_id);
    setPriority(String(rule.priority));
  }
  // The set is read with a fallback rather than an assertion, the way the other screens of this area
  // read theirs: the loading state above has already been returned for.
  const knownCategories = categories.data?.categories ?? [];
  const chosen = categoryId ?? knownCategories[0]?.id ?? "";

  const afterWriting = (): void => {
    void client.invalidateQueries();
    void navigate(RULES_PATH);
  };
  const save = useMutation({
    mutationFn: (submission: RuleSubmission) =>
      creating ? createRule(submission) : editRule(ruleId ?? "", submission),
    onSuccess: afterWriting,
    onError: (error: unknown) => {
      setRefused(refusalOf(error));
    },
  });
  const remove = useMutation({
    mutationFn: () => deleteRule(ruleId ?? ""),
    onSuccess: afterWriting,
    onError: (error: unknown) => {
      setRefused(refusalOf(error));
    },
  });
  const changeState = useMutation({
    mutationFn: (state: "ACTIVE" | "PAUSED") => setRuleState(ruleId ?? "", state),
    onSuccess: afterWriting,
    onError: (error: unknown) => {
      setRefused(refusalOf(error));
    },
  });

  if (categories.isPending || viewer.isPending || (!creating && held.isPending)) {
    return (
      <Section>
        <span className="sr-only">Loading the rule</span>
        <div className="skeleton h-40" aria-hidden="true" />
      </Section>
    );
  }

  const unreadable = held.error instanceof ApiError ? held.error.message : null;
  if (unreadable !== null) {
    return (
      <div className="flex flex-col gap-6">
        <Banner title="This rule could not be read" tone="alert">
          {unreadable}
        </Banner>
        <div>
          <Link className={LINK_BUTTON} to={RULES_PATH}>
            Back to the rules
          </Link>
        </div>
      </div>
    );
  }

  const heldConditions = conditions ?? [];
  const chosenCategory: CategoryFacts | undefined = knownCategories.find((one) => one.id === chosen);
  const count = (rules.data?.rules.length ?? 0) + (creating ? 1 : 0);
  const taken = (rules.data?.rules ?? [])
    .filter((one) => one.id !== ruleId)
    .map((one) => String(one.priority))
    .join(", ");
  const accountOptions = (accounts.data?.accounts ?? [])
    .filter((account) => account.status === "ACTIVE")
    .map((account) => ({ id: account.id, name: account.name }));

  function addCondition(kind: ConditionKind): void {
    setConditions([...heldConditions, { key: `${kind}-${crypto.randomUUID()}`, kind, ...A_DESCRIPTION }]);
  }

  function changeCondition(changed: Condition): void {
    setConditions(heldConditions.map((one) => (one.key === changed.key ? changed : one)));
  }

  function removeCondition(key: string): void {
    setConditions(heldConditions.filter((one) => one.key !== key));
  }

  /** The rule as it is to stand, which is the four alternatives gathered back into one shape. */
  function submissionOf(): RuleSubmission {
    const of = (kind: ConditionKind): Condition | undefined =>
      heldConditions.find((one) => one.kind === kind);
    const description = of("description");
    const payee = of("payee");
    const amount = of("amount");
    const account = of("account");
    return {
      category_id: chosen,
      priority: Number(priority === "" ? "0" : priority),
      description_test: description === undefined || description.value === "" ? null : description.test,
      description_value:
        description === undefined || description.value === "" ? null : description.value,
      payee_test: payee === undefined || payee.value === "" ? null : payee.test,
      payee_value: payee === undefined || payee.value === "" ? null : payee.value,
      amount_min_minor: amount === undefined ? null : minorUnitsOf(amount.min),
      amount_max_minor: amount === undefined ? null : minorUnitsOf(amount.max),
      account_id: account === undefined || account.value === "" ? null : account.value,
    };
  }

  function submit(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    // The one refusal a screen makes: `RuleSubmission` carries minor units as integers (`SPD-R01`),
    // so text that is not an amount has nothing to send and no request for the API to answer.
    const notAnAmount = heldConditions
      .filter((one) => one.kind === "amount")
      .flatMap((one) => [one.min, one.max])
      .some((text) => text.trim() !== "" && minorUnitsOf(text) === null);
    if (notAnAmount) {
      setAmountRefused("Amounts are written as digits, like -12.50.");
      return;
    }
    setAmountRefused(null);
    save.mutate(submissionOf());
  }

  return (
    <form className="flex min-w-0 flex-col gap-6" onSubmit={submit}>
      <div>
        <h1 className="m-0 text-2xl font-semibold">
          {creating ? "New rule" : `Rule for ${chosenCategory?.name ?? "a category"}`}
        </h1>
        <p className="mt-1 text-sm text-text-muted">
          {`Priority ${priority === "" ? "—" : priority} of ${String(count)} rules. `}
          {`A transaction matching every condition below is stored with ${chosenCategory?.name ?? "this category"}, `}
          and the rules after this one are not tried for it (CAT-R15).
        </p>
      </div>

      <Section>
        <div className="flex flex-wrap items-end gap-4">
          <Field
            label="Category it assigns"
            htmlFor="rule-category"
            hint="The household's own set (CAT-R11)."
          >
            <select
              className={inputClass()}
              id="rule-category"
              value={chosen}
              disabled={!mayWrite}
              onChange={(event) => setCategoryId(event.target.value)}
            >
              {knownCategories.map((category) => (
                <option key={category.id} value={category.id}>
                  {`${category.name} · ${kindWords(category.kind)}`}
                </option>
              ))}
            </select>
          </Field>
          <Field
            label="Priority"
            htmlFor="rule-priority"
            hint={`Lowest is tried first, and one priority belongs to one rule (CAT-R12). Taken: ${taken === "" ? "none yet" : taken}.`}
            error={refused?.field === "priority" ? refused.message : null}
          >
            <input
              className={inputClass(refused?.field === "priority")}
              id="rule-priority"
              inputMode="numeric"
              value={priority}
              disabled={!mayWrite}
              onChange={(event) => setPriority(event.target.value)}
            />
          </Field>
          <div className="flex flex-col gap-1">
            <span className="text-sm font-semibold">State</span>
            <span className="flex items-center gap-2">
              <Pill>{stateWords(rule?.state ?? "ACTIVE")}</Pill>
              {mayWrite && !creating ? (
                <Button
                  variant="quiet"
                  onClick={() =>
                    changeState.mutate(rule?.state === "ACTIVE" ? "PAUSED" : "ACTIVE")
                  }
                >
                  {rule?.state === "ACTIVE" ? "Pause this rule" : "Resume this rule"}
                </Button>
              ) : null}
            </span>
            <span className="text-xs text-text-muted">
              A paused rule is skipped for new transactions, and what it matched before stays as it is
              (CAT-R19, CAT-S21).
            </span>
          </div>
        </div>
      </Section>

      <Section>
        <h2 className="mt-0 mb-2 text-lg font-semibold">Conditions</h2>
        <Note>
          Every condition has to hold (CAT-R13). A description test, a payee test, an amount range and
          an account are the four kinds, and one rule may hold several.
        </Note>
        <div className="mt-4 flex flex-col gap-3">
          {heldConditions.map((condition, index) => (
            <ConditionRow
              key={condition.key}
              condition={condition}
              number={index + 1}
              accounts={accountOptions}
              onChange={changeCondition}
              onRemove={() => removeCondition(condition.key)}
            />
          ))}
          {heldConditions.length === 0 ? (
            <p className="m-0 text-sm text-text-muted">
              No conditions yet. A rule with none would match every transaction, and the API refuses
              one (CAT-R12).
            </p>
          ) : null}
        </div>
        {mayWrite ? (
          <div className="mt-4 flex flex-wrap gap-2">
            <Button variant="quiet" onClick={() => addCondition("description")}>
              Add a description test
            </Button>
            <Button variant="quiet" onClick={() => addCondition("payee")}>
              Add a payee test
            </Button>
            <Button variant="quiet" onClick={() => addCondition("amount")}>
              Add an amount range
            </Button>
            <Button variant="quiet" onClick={() => addCondition("account")}>
              Add an account
            </Button>
          </div>
        ) : null}
        <p className="mt-3 mb-0 text-xs text-text-muted">
          An amount range has a minimum and a maximum, either of which may be left out (CAT-R13).
        </p>
        {amountRefused === null ? null : (
          <div className="mt-4">
            <Banner title="That is not an amount" tone="alert">
              {amountRefused}
            </Banner>
          </div>
        )}
        {refused !== null && refused.field !== null && refused.field !== "priority" ? (
          <div className="mt-4">
            <Banner title={refused.message} tone="alert" />
          </div>
        ) : null}
      </Section>

      <Section>
        <h2 className="mt-0 mb-2 text-lg font-semibold">What a match is compared against</h2>
        <Note>
          CAT-R14: the description and the payee are compared in a normalized form — lower case,
          punctuation and repeated spaces set aside — and the stored description is never rewritten
          (ACC-R24).
        </Note>
        <div className="mt-4 flex flex-col gap-2">
          {heldConditions
            .filter(
              (one) =>
                (one.kind === "description" || one.kind === "payee") && one.value.trim() !== "",
            )
            .map((one) => (
              <div key={one.key} className="flex flex-wrap items-center gap-2 text-sm">
                <span className="text-text-muted">{TEST_WORDS_NAME[one.kind]}</span>
                <span>{one.value}</span>
                <span aria-hidden="true">→</span>
                <span className="money rounded-md border border-line px-2 py-0.5">
                  {normalize(one.value)}
                </span>
                <span className="text-text-muted">
                  is how it is compared
                </span>
              </div>
            ))}
          {heldConditions.some(
            (one) => (one.kind === "description" || one.kind === "payee") && one.value.trim() !== "",
          ) ? null : (
            <p className="m-0 text-sm text-text-muted">
              A description test or a payee test would be shown here, as the text it compares.
            </p>
          )}
        </div>
      </Section>

      {creating ? null : (
        <Section>
          <h2 className="mt-0 mb-2 text-lg font-semibold">
            Applying this rule to what already exists
          </h2>
          <Note>
            A rule applies to new transactions by itself. Applying it to ones already stored is a
            second, explicit act (CAT-R20): its report changes nothing, and the act names the count it
            would change before it runs. The figure counts only what you may see (CAT-R23), and it
            leaves out the rows a member has already categorized (CAT-R17, CAT-R22).
          </Note>
          <div className="mt-4">
            <Link className={LINK_BUTTON} to={`${RULES_PATH}/${ruleId ?? ""}/apply`}>
              Apply to existing…
            </Link>
          </div>
        </Section>
      )}

      {mayWrite ? (
        <Section>
          <h2 className="mt-0 mb-2 text-lg font-semibold">Saving this rule</h2>
          <div className="flex flex-wrap gap-2">
            <Button type="submit" disabled={save.isPending}>
              Save
            </Button>
            <Button variant="quiet" onClick={() => void navigate(RULES_PATH)}>
              Cancel
            </Button>
            {creating ? null : (
              <Button variant="quiet" onClick={() => remove.mutate()}>
                Delete this rule
              </Button>
            )}
          </div>
          <p className="mt-3 mb-0 text-xs text-text-muted">
            Saving changes what happens to transactions created from now on. It does not touch a
            transaction already stored, and it does not overwrite a category a member has set
            (CAT-R17).
          </p>
          {refused === null || refused.field !== null ? null : (
            <div className="mt-4">
              <Banner title={refused.message} tone="alert" />
            </div>
          )}
        </Section>
      ) : (
        <Section>
          <Banner title="Read only">
            A Viewer cannot create, change, pause or delete a rule (CAT-R19, CAT-S15).
          </Banner>
        </Section>
      )}
    </form>
  );
}

/**
 * Settings → Categories, the set: every category, its colour, its kind, and the month's figures.
 *
 * `docs/mocks/phase-04-categories/categories.html` is the reference, and four of its decisions are
 * here. A category is a colour **and** a name everywhere it appears, because a swatch alone would
 * carry the identity by colour (`SPD-R34`). The kind is a fact and not a control, because `CAT-R07`
 * fixes it at creation. Deleting is a panel whose counts are read before the delete is pressed, from
 * the one route that answers a category and what names it together (`CAT-R08`), and both of the
 * refusals a delete meets are drawn beside the form that caused them (`CAT-R07`, `CAT-R09`). What a
 * Viewer sees is the same set and none of the controls, absent rather than disabled (`CAT-R06`).
 *
 * The month's figures are `CAT-R34`'s one computation, and the panel says what they are made of —
 * the month, the household's own zone and how many transactions they cover — so an incomplete figure
 * is never read as a complete one (`CAT-R32`, `CAT-R35`).
 *
 * The row's three acts are drawn as icons by
 * `docs/mocks/phase-20-confirmations-and-icon-acts/categories.html`: Rename is the pencil, Recolor the
 * paint drop and Delete the trashcan, and each carries its words as its accessible name and as its
 * tooltip, so no act here is named by its drawing alone (`SPD-R37`).
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent, type JSX } from "react";
import { Link } from "react-router";

import {
  type CategoryFacts,
  type CategoryColor,
  type CategoryKind,
  createCategory,
  deleteCategory,
  readCategories,
  readMonthlyTotals,
  readOneCategory,
  readRules,
  recolorCategory,
  renameCategory,
} from "../../lib/api/categories";
import { ApiError } from "../../lib/api/client";
import {
  Banner,
  Button,
  Field,
  IconButton,
  Note,
  Pill,
  Placeholder,
  Section,
  Totals,
  TotalsItem,
  controlBand,
  inputClass,
} from "../../components/ui/primitives";
import { PencilGlyph, RecolorGlyph, TrashGlyph } from "../../app/icons";
import { money } from "../accounts/wording";
import { useViewer } from "../identity/useViewer";
import {
  COLOR_TOKENS,
  colorToken,
  colorWords,
  kindWords,
  thisMonth,
} from "./wording";

/** `CAT-R04`: the limit the panel names, which is the domain's own and not a screen's choice. */
const CATEGORY_LIMIT = 100;

/** A link that reads as a control, drawn where a screen offers a way to another screen. */
const LINK_BUTTON =
  "rounded-md border border-line-strong px-4 py-2 text-sm font-semibold text-text";

/** The colour a new category starts on, which is the first of the palette (`CAT-R05`). */
const A_NEW_CATEGORY = { name: "", kind: "EXPENSE" as CategoryKind, color: "chart-1" as CategoryColor };

function refusalOf(error: unknown): ApiError | null {
  return error instanceof ApiError ? error : null;
}

/** `CAT-R05`, `SPD-R34`: the swatch and the name, which is how every chip here is drawn. */
function Chip({ color, name }: { color: string; name: string }): JSX.Element {
  return (
    <span className="flex items-center gap-2">
      <span
        aria-hidden="true"
        className="inline-block size-2.5 rounded-full"
        style={{ background: colorToken(color) }}
      />
      <span>{name}</span>
    </span>
  );
}

/** The palette a colour is chosen from: eight swatches, each named as the token it is (`CAT-R05`). */
function ColorPicker({
  chosen,
  onChoose,
  label,
}: {
  chosen: string;
  onChoose: (color: CategoryColor) => void;
  label: string;
}): JSX.Element {
  return (
    <div className="flex flex-wrap gap-2" role="group" aria-label={label}>
      {COLOR_TOKENS.map((token) => (
        <button
          key={token}
          type="button"
          aria-pressed={token === chosen}
          aria-label={`Color ${colorWords(token)}`}
          onClick={() => onChoose(token as CategoryColor)}
          className={`flex items-center gap-2 rounded-md border px-2 py-1 text-xs ${
            token === chosen ? "border-accent-text text-accent-text" : "border-line-strong text-text"
          }`}
        >
          <span
            aria-hidden="true"
            className="inline-block size-2.5 rounded-full"
            style={{ background: colorToken(token) }}
          />
          {colorWords(token)}
        </button>
      ))}
    </div>
  );
}

/** `CAT-R02`, `CAT-R05`: the name a category is to hold, and the colour it is to carry. */
function RenamePanel({
  category,
  onDone,
}: {
  category: CategoryFacts;
  onDone: () => void;
}): JSX.Element {
  const [name, setName] = useState(category.name);
  const [refused, setRefused] = useState<ApiError | null>(null);
  const save = useMutation({
    mutationFn: () => renameCategory(category.id, name),
    onSuccess: onDone,
    onError: (error: unknown) => {
      setRefused(refusalOf(error));
    },
  });
  return (
    <div className="flex flex-col gap-3">
      <Field
        label={`Rename ${category.name}`}
        htmlFor={`rename-${category.id}`}
        hint="Up to 40 characters, and unlike any other name you have"
        error={refused?.field === "name" ? refused.message : null}
      >
        <input
          className={inputClass(refused?.field === "name")}
          id={`rename-${category.id}`}
          value={name}
          onChange={(event) => setName(event.target.value)}
        />
      </Field>
      <Note>Renaming keeps every transaction, rule and bill it names.</Note>
      <span className="flex flex-wrap gap-2">
        <Button onClick={() => save.mutate()} disabled={save.isPending}>
          Save name
        </Button>
        <Button variant="quiet" onClick={onDone}>
          Cancel
        </Button>
      </span>
      {refused === null ? null : <Banner title={refused.message} tone="alert" />}
    </div>
  );
}

/** A count and the word it counts, singular where there is one of it. */
function countWords(count: number, one: string, many: string): string {
  return `${String(count)} ${count === 1 ? one : many}`;
}

/**
 * `CAT-R07` to `CAT-R09`: deleting a category, which is a panel rather than a button.
 *
 * The counts come from the one route that answers a category and what names it together, so what the
 * member reads before pressing is read at the same moment as the category it is about. The target is
 * required: a delete that names none sends no target and the domain refuses it, and a target of the
 * other kind is refused naming both kinds — both refusals arrive here as the API's own words and are
 * drawn beside the form that caused them.
 */
function DeletePanel({
  category,
  candidates,
  onDone,
}: {
  category: CategoryFacts;
  candidates: CategoryFacts[];
  onDone: () => void;
}): JSX.Element {
  const usage = useQuery({
    queryKey: ["category", category.id],
    queryFn: () => readOneCategory(category.id),
  });
  const [target, setTarget] = useState("");
  const [refused, setRefused] = useState<ApiError | null>(null);
  const remove = useMutation({
    // `CAT-R09`: no target is no query word at all, and it is the API that refuses it.
    mutationFn: () => deleteCategory(category.id, target === "" ? null : target),
    onSuccess: onDone,
    onError: (error: unknown) => {
      setRefused(refusalOf(error));
    },
  });

  const counts = usage.data?.usage;
  const names =
    counts === undefined
      ? "Reading what it names…"
      : `Used by ${countWords(counts.transactions, "transaction", "transactions")}, ` +
        `${countWords(counts.split_parts, "split part", "split parts")}, ` +
        `${countWords(counts.rules, "rule", "rules")} and ` +
        `${countWords(counts.bills, "bill", "bills")}. Everything that names it moves to the ` +
        "category you pick.";

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-col gap-1">
        <span className="text-sm font-semibold">Delete {category.name}</span>
        <span className="flex items-center gap-2">
          <Chip color={category.color} name={category.name} />
          <Pill>{kindWords(category.kind)}</Pill>
        </span>
        <span className="text-xs text-text-muted">{names}</span>
      </div>
      <Field
        label="Move them to"
        htmlFor={`target-${category.id}`}
        hint="Another category of the same kind, or uncategorized."
      >
        <select
          className={inputClass()}
          id={`target-${category.id}`}
          value={target}
          onChange={(event) => setTarget(event.target.value)}
        >
          <option value="">Choose a category…</option>
          {candidates.map((candidate) => (
            <option key={candidate.id} value={candidate.id}>
              {`${candidate.name} · ${kindWords(candidate.kind)}`}
            </option>
          ))}
          <option value="uncategorized">Leave uncategorized</option>
        </select>
      </Field>
      <span className="flex flex-wrap gap-2">
        <Button onClick={() => remove.mutate()} disabled={remove.isPending}>
          {`Delete ${category.name}`}
        </Button>
        <Button variant="quiet" onClick={onDone}>
          Cancel
        </Button>
      </span>
      {refused === null ? null : <Banner title={refused.message} tone="alert" />}
      {usage.error instanceof ApiError ? (
        <Banner title="What this category names could not be read" tone="alert">
          {usage.error.message}
        </Banner>
      ) : null}
    </div>
  );
}

/** `CAT-R05`: the colour a category is to carry, chosen from the project's chart palette. */
function RecolorPanel({
  category,
  onDone,
}: {
  category: CategoryFacts;
  onDone: () => void;
}): JSX.Element {
  const [color, setColor] = useState<CategoryColor>(category.color);
  const [refused, setRefused] = useState<ApiError | null>(null);
  const save = useMutation({
    mutationFn: () => recolorCategory(category.id, color),
    onSuccess: onDone,
    onError: (error: unknown) => {
      setRefused(refusalOf(error));
    },
  });
  return (
    <div className="flex flex-col gap-3">
      <ColorPicker chosen={color} onChoose={setColor} label="Color" />
      <span className="flex flex-wrap gap-2">
        <Button onClick={() => save.mutate()} disabled={save.isPending}>
          Save color
        </Button>
        <Button variant="quiet" onClick={onDone}>
          Cancel
        </Button>
      </span>

      {refused === null ? null : <Banner title={refused.message} tone="alert" />}
    </div>
  );
}
/** Which panel is open on which row, which is one at a time: the row's own editor. */
type OpenPanel = { kind: "rename" | "recolor" | "delete"; id: string };

export function CategoriesScreen(): JSX.Element {
  const client = useQueryClient();
  const viewer = useViewer();
  const month = thisMonth();
  const currency = viewer.data?.household.currency ?? "USD";
  // The role is unknown until `/api/me` answers, and a control is drawn only for a member who may
  // have it: a Viewer is offered nothing it would be refused (`CAT-R06`, `IDN-R12`).
  const mayWrite = viewer.data !== undefined && viewer.data.member.role !== "VIEWER";

  const categories = useQuery({ queryKey: ["categories"], queryFn: readCategories });
  const totals = useQuery({
    queryKey: ["categories", "totals", month],
    queryFn: () => readMonthlyTotals(month),
  });
  const rules = useQuery({ queryKey: ["category-rules"], queryFn: readRules });

  const [draft, setDraft] = useState(A_NEW_CATEGORY);
  const [refused, setRefused] = useState<ApiError | null>(null);
  const [open, setOpen] = useState<OpenPanel | null>(null);

  const afterWriting = (): void => {
    setOpen(null);
    void client.invalidateQueries();
  };
  const add = useMutation({
    mutationFn: () => createCategory({ name: draft.name, kind: draft.kind, color: draft.color }),
    onSuccess: () => {
      setDraft(A_NEW_CATEGORY);
      setRefused(null);
      void client.invalidateQueries();
    },
    onError: (error: unknown) => {
      setRefused(refusalOf(error));
    },
  });

  if (categories.isPending || totals.isPending || viewer.isPending) {
    return (
      <Section>
        <span className="sr-only">Loading the categories</span>
        <div className="skeleton h-40" aria-hidden="true" />
      </Section>
    );
  }

  if (categories.error instanceof ApiError) {
    return (
      <div className="flex flex-col gap-6">
        <h1 className="m-0 text-2xl font-semibold">Categories</h1>
        {/* A failed read is one short banner (`docs/amendments/000-vision-plain-words-second-pass.md`
            section 2): the server's own sentence says nothing a member can act on. */}
        <Banner title="Couldn't load categories." tone="alert" />
        <div>
          <Button onClick={() => void categories.refetch()}>Try again</Button>
        </div>
      </div>
    );
  }

  const held = categories.data?.categories ?? [];
  const figures = totals.data;
  const byCategory = new Map((figures?.categories ?? []).map((one) => [one.category_id, one]));
  const rulesByCategory = new Map<string, number>();
  for (const rule of rules.data?.rules ?? []) {
    rulesByCategory.set(rule.category_id, (rulesByCategory.get(rule.category_id) ?? 0) + 1);
  }
  const incomeCount = held.filter((one) => one.kind === "INCOME").length;

  function submit(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    add.mutate();
  }

  function rowOf(category: CategoryFacts): JSX.Element {
    const figure = byCategory.get(category.id);
    const spending = category.kind === "EXPENSE" && figure !== undefined ? figure.amount_minor : null;
    const income = category.kind === "INCOME" && figure !== undefined ? figure.amount_minor : null;
    return (
      <tr key={category.id}>
        <td className="border-b border-line p-2">
          <Chip color={category.color} name={category.name} />
        </td>
        <td className="border-b border-line p-2">
          <Pill>{kindWords(category.kind)}</Pill>
        </td>
        <td className="money border-b border-line p-2 text-right">
          {spending === null ? "—" : money(spending, currency)}
        </td>
        <td className="money border-b border-line p-2 text-right">
          {income === null ? "—" : money(income, currency)}
        </td>
        <td className="border-b border-line p-2">{rulesByCategory.get(category.id) ?? 0}</td>
        <td className="border-b border-line whitespace-nowrap p-2 pr-0">
          {mayWrite ? (
            <span className="flex flex-nowrap gap-2">
              <IconButton
                label="Rename"
                onClick={() => setOpen({ kind: "rename", id: category.id })}
              >
                <PencilGlyph />
              </IconButton>
              <IconButton
                label="Recolor"
                onClick={() => setOpen({ kind: "recolor", id: category.id })}
              >
                <RecolorGlyph />
              </IconButton>
              <IconButton label="Delete" onClick={() => setOpen({ kind: "delete", id: category.id })}>
                <TrashGlyph />
              </IconButton>
            </span>
          ) : null}
        </td>
      </tr>
    );
  }
  /**
   * The open row's panel, drawn as a second row right under its category, so what it is about is the
   * row above it rather than a panel somewhere else on the page.
   */
  function panels(): JSX.Element[] {
    if (open === null) {
      return [];
    }
    const category = held.find((one) => one.id === open.id);
    if (category === undefined) {
      return [];
    }
    return [
      <tr key={`${open.id}-panel`}>
        <td className="border-b border-line bg-surface-high p-4" colSpan={6}>
          {open.kind === "rename" ? <RenamePanel category={category} onDone={afterWriting} /> : null}
          {open.kind === "recolor" ? (
            <RecolorPanel category={category} onDone={afterWriting} />
          ) : null}
          {open.kind === "delete" ? (
            <DeletePanel
              category={category}
              candidates={held.filter(
                (one) => one.id !== category.id && one.kind === category.kind,
              )}
              onDone={afterWriting}
            />
          ) : null}
        </td>
      </tr>,
    ];
  }

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        <h1 className="m-0 text-2xl font-semibold">Categories</h1>
        <p className="mt-1 text-sm text-text-muted">
          Group your spending and income. Everyone in the household shares the same list.
        </p>
      </div>

      <Section>
        <Totals>
          <TotalsItem
            label="Categories"
            value={`${String(held.length)} of ${String(CATEGORY_LIMIT)}`}
          />
          <TotalsItem label="Income" value={String(incomeCount)} />
          <TotalsItem label="Expense" value={String(held.length - incomeCount)} />
          <TotalsItem
            label="Transactions this month"
            value={`${String(figures?.counted ?? 0)} transactions`}
          />
          <TotalsItem
            label="Uncategorized this month"
            value={money(figures?.uncategorized.amount_minor ?? 0, currency)}
          />
        </Totals>
      </Section>

      {held.length === 0 ? (
        <Section>
          <Placeholder title="No categories yet">
            <p>Every transaction is uncategorized until you add one.</p>
          </Placeholder>
          {mayWrite ? (
            <div className="mt-4">
              <Button
                onClick={() => {
                  // The act is the form below, so the way out of this state is the field itself.
                  document.getElementById("new-name")?.focus();
                }}
              >
                Add a category
              </Button>
            </div>
          ) : null}
        </Section>
      ) : (
        <Section>
          <table className="w-full min-w-[48rem] border-collapse text-sm">
            <thead>
              <tr className="text-left text-text-muted">
                {/* Decisions 6 and 7 of `docs/mocks/phase-17-filters-and-tables/README.md`: the
                    *Category* column holds the longest words of a row, so it takes the width the other
                    columns leave. Every other column is then exactly as wide as what it holds, and the
                    *Actions* column — three small presses — is no wider than those presses, stands at
                    the table's right edge and holds no space after the last of them. */}
                <th scope="col" className="w-full border-b border-line p-2">
                  Category
                </th>
                <th scope="col" className="border-b border-line p-2">
                  Kind
                </th>
                <th scope="col" className="border-b border-line p-2">
                  Spent
                </th>
                <th scope="col" className="border-b border-line p-2">
                  Received
                </th>
                <th scope="col" className="border-b border-line p-2">
                  Rules
                </th>
                <th scope="col" className="border-b border-line whitespace-nowrap p-2 pr-0">
                  Actions
                </th>
              </tr>
            </thead>
            <tbody>
              {held.map((category) => rowOf(category))}
              <tr key="uncategorized">
                <td className="border-b border-line p-2">
                  <span className="block font-semibold">Uncategorized</span>
                  <span className="block text-xs text-text-muted">not a category</span>
                </td>
                <td className="border-b border-line p-2">—</td>
                <td className="money border-b border-line p-2 text-right">
                  {money(figures?.uncategorized.amount_minor ?? 0, currency)}
                </td>
                {/* `CAT-R33`: money that came in with no category, apart from that spending. */}
                <td className="money border-b border-line p-2 text-right">
                  {(figures?.uncategorized.income_minor ?? 0) === 0
                    ? "—"
                    : money(figures?.uncategorized.income_minor ?? 0, currency)}
                </td>
                <td className="border-b border-line p-2">—</td>
                <td className="border-b border-line whitespace-nowrap p-2 pr-0">
                  <span className="flex flex-nowrap items-center gap-2">
                    <span>{`${String(figures?.uncategorized.counted ?? 0)} this month`}</span>
                    {/* `NAV-R13`: outside the money area the queue is named in full, because "To
                        review" alone does not say which of the two queues it means. */}
                    <Link className={LINK_BUTTON} to="/transactions/review">
                      Transactions to review
                    </Link>
                  </span>
                </td>
              </tr>
              {panels()}
            </tbody>
          </table>
          <Note>
            Setup starts you with fourteen. You can rename, recolor or delete any of them, up to 100
            in all.
          </Note>
        </Section>
      )}

      {mayWrite ? (
        <Section>
          <h2 className="mt-0 mb-4 text-lg font-semibold">New category</h2>
          <Note>A new category for spending or income.</Note>
          {/* Laid out from the top (`items-start`), not from the bottom: the three titles stand on one
              line whatever stands under a control, and every control stands in the band a box is
              (`controlBand`), so the boxes, the swatches and the buttons share one line under them. */}
          <form className="mt-4 flex flex-wrap items-start gap-4" onSubmit={submit}>
            <Field
              label="Name"
              htmlFor="new-name"
              hint="Up to 40 characters, and unlike any other name you have"
              error={refused?.field === "name" ? refused.message : null}
            >
              <input
                className={inputClass(refused?.field === "name")}
                id="new-name"
                value={draft.name}
                onChange={(event) => setDraft({ ...draft, name: event.target.value })}
              />
            </Field>
            <Field
              label="Kind"
              htmlFor="new-kind"
              hint="Can't be changed later"
            >
              <select
                className={inputClass()}
                id="new-kind"
                value={draft.kind}
                onChange={(event) => setDraft({ ...draft, kind: event.target.value as CategoryKind })}
              >
                <option value="EXPENSE">Expense</option>
                <option value="INCOME">Income</option>
              </select>
            </Field>
            <div className="flex flex-col gap-1">
              <span className="text-sm font-semibold">Color</span>
              <div className={`flex ${controlBand} flex-wrap items-center gap-2`}>
                <ColorPicker
                  chosen={draft.color}
                  onChoose={(color) => setDraft({ ...draft, color })}
                  label="Color of the new category"
                />
              </div>
              <span className="text-xs text-text-muted">Two categories can share a color.</span>
            </div>
            {/* The buttons stand where the controls do rather than under the titles: `pt-6` is a
                title's own line (`text-sm`'s 1.25rem) and the gap beneath it (`gap-1`). */}
            <div className={`flex ${controlBand} flex-wrap items-center gap-2 pt-6`}>
              <Button type="submit" disabled={add.isPending}>
                Add category
              </Button>
              <Button variant="quiet" onClick={() => setDraft(A_NEW_CATEGORY)}>
                Cancel
              </Button>
            </div>
          </form>
          {refused === null || refused.field !== null ? null : (
            <div className="mt-4">
              <Banner title={refused.message} tone="alert" />
            </div>
          )}
        </Section>
      ) : (
        <Section>
          <Banner title="View only.">You can read the list, and not change it.</Banner>
        </Section>
      )}
    </div>
  );
}



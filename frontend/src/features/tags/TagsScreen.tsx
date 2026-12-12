/**
 * Settings → Categories → Tags: the household's tags, and the four acts on one (`TAG-R01` to `R08`).
 *
 * `docs/mocks/phase-16-tags/settings-tags.html` and `settings-tags-states.html` are the reference,
 * and five of their decisions are here. **A tag is a colour *and* a name** everywhere it appears, so
 * the pill carries the word and the dot, and a palette swatch is named as the colour it is
 * (`TAG-R04`, `SPD-R34`). **A scope is a fact once the tag is made**: the create form chooses it and
 * the rename and recolour panels do not offer it, because moving one would silently strip the tag
 * from every transaction of another category (`TAG-R04`). **The set is the read a delete is confirmed
 * from**, so the panel says the row's own count before the member presses anything and nothing is
 * read a second time (`TAG-R08`). **A Viewer reads the same set and is offered none of the acts**,
 * absent rather than disabled (`TAG-R07`). And **the limit is a panel rather than a refused form**:
 * where the household holds two hundred tags the screen says so and says what to do about it, and no
 * *Create the tag* button is drawn at all (`TAG-R05`).
 *
 * **What is not on this screen, and why.** A tag's scope is shown as the category's name or as
 * *Everywhere* (`TAG-R04`), and the delete panel is drawn under the row it is about, so what it
 * removes is the row above it rather than a panel somewhere else — the arrangement the categories
 * screen uses. The rename and recolour panels are the same two acts the categories screen offers,
 * with the one difference this spec makes: neither can move a scope.
 *
 * **The words are the approved pages'**, which are written in ASD-STE100: the sentence under the
 * heading, the two hints, the note under the table, the two refusals of the name rule, the panel
 * that names the limit, and the delete panel's two sentences.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent, type JSX } from "react";

import {
  type TagColor,
  type TagFacts,
  type TagRowFacts,
  createTag,
  deleteTag,
  readTags,
  recolorTag,
  renameTag,
} from "../../lib/api/tags";
import { ApiError } from "../../lib/api/client";
import { readCategories } from "../../lib/api/categories";
import {
  Banner,
  Button,
  Field,
  Note,
  Placeholder,
  Section,
  Totals,
  TotalsItem,
  controlBand,
  inputClass,
} from "../../components/ui/primitives";
import { useViewer } from "../identity/useViewer";
import { COLOR_TOKENS, TAG_LIMIT, colorToken, colorWords, scopeWords } from "./wording";

/** The colour a new tag starts on, which is the first of the palette (`TAG-R03`). */
const A_NEW_TAG = { name: "", scope: "", color: "chart-1" as TagColor };

function refusalOf(error: unknown): ApiError | null {
  return error instanceof ApiError ? error : null;
}

/** A count and the word it counts, singular where there is one of it. */
function countWords(count: number, one: string, many: string): string {
  return `${String(count)} ${count === 1 ? one : many}`;
}

/** `TAG-R04`, `SPD-R34`: the colour and the name together, which is how a tag is drawn here. */
function TagPill({ color, name }: { color: string; name: string }): JSX.Element {
  return (
    <span className="inline-flex items-center gap-2 rounded-full border border-line-strong bg-surface-high px-2 py-0.5 text-xs">
      <span
        aria-hidden="true"
        className="inline-block size-2.5 rounded-full"
        style={{ background: colorToken(color) }}
      />
      <span>{name}</span>
    </span>
  );
}

/** The palette a colour is chosen from: eight swatches, each named as the colour it is (`TAG-R03`). */
function ColorPicker({
  chosen,
  onChoose,
  label,
}: {
  chosen: string;
  onChoose: (color: TagColor) => void;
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
          onClick={() => onChoose(token as TagColor)}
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

/** `TAG-R02`, `TAG-R04`: the name a tag is to hold, and the two things the act does not move. */
function RenamePanel({ tag, onDone }: { tag: TagFacts; onDone: () => void }): JSX.Element {
  const [name, setName] = useState(tag.name);
  const [refused, setRefused] = useState<ApiError | null>(null);
  const save = useMutation({
    mutationFn: () => renameTag(tag.id, name),
    onSuccess: onDone,
    onError: (error: unknown) => {
      setRefused(refusalOf(error));
    },
  });
  return (
    <div className="flex flex-col gap-3">
      <Field
        label={`Rename ${tag.name}`}
        htmlFor={`rename-${tag.id}`}
        hint={`The scope stays ${scopeWords(tag.category_name)}. The tag's colour stays ${colorWords(tag.color)}.`}
        error={refused?.field === "name" ? refused.message : null}
      >
        <input
          className={inputClass(refused?.field === "name")}
          id={`rename-${tag.id}`}
          value={name}
          onChange={(event) => setName(event.target.value)}
        />
      </Field>
      <span className="flex flex-wrap gap-2">
        <Button onClick={() => save.mutate()} disabled={save.isPending}>
          Save the name
        </Button>
        <Button variant="quiet" onClick={onDone}>
          Cancel
        </Button>
      </span>
      {refused === null || refused.field === "name" ? null : (
        <Banner title={refused.message} tone="alert" />
      )}
    </div>
  );
}

/** `TAG-R03`, `TAG-R04`: the colour a tag is to carry, chosen from the project's chart palette. */
function RecolorPanel({ tag, onDone }: { tag: TagFacts; onDone: () => void }): JSX.Element {
  const [color, setColor] = useState<TagColor>(tag.color);
  const [refused, setRefused] = useState<ApiError | null>(null);
  const save = useMutation({
    mutationFn: () => recolorTag(tag.id, color),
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
          Save the color
        </Button>
        <Button variant="quiet" onClick={onDone}>
          Cancel
        </Button>
      </span>
      {refused === null ? null : <Banner title={refused.message} tone="alert" />}
    </div>
  );
}

/**
 * `TAG-R08`: deleting a tag, which says what it removes before it removes it.
 *
 * The count is the row's own, read with the set: that is the read a delete is confirmed from, so
 * nothing is asked for again here and the number the member reads is the number the act removes.
 */
function DeletePanel({ tag, onDone }: { tag: TagRowFacts; onDone: () => void }): JSX.Element {
  const [refused, setRefused] = useState<ApiError | null>(null);
  const remove = useMutation({
    mutationFn: () => deleteTag(tag.id),
    onSuccess: onDone,
    onError: (error: unknown) => {
      setRefused(refusalOf(error));
    },
  });
  return (
    <div className="flex flex-col gap-3">
      <span className="text-sm font-semibold">{`Delete the tag ${tag.name}?`}</span>
      <span className="text-xs text-text-muted">
        {`The tag comes off ${countWords(tag.transactions, "transaction", "transactions")}. ` +
          "Spendle keeps the transactions and all their other tags."}
      </span>
      <span className="flex flex-wrap gap-2">
        <Button variant="danger" onClick={() => remove.mutate()} disabled={remove.isPending}>
          Delete
        </Button>
        <Button variant="quiet" onClick={onDone}>
          Keep it
        </Button>
      </span>
      {refused === null ? null : <Banner title={refused.message} tone="alert" />}
    </div>
  );
}



/** Which panel is open on which row, which is one at a time: the row's own editor. */
type OpenPanel = { kind: "rename" | "recolor" | "delete"; id: string };

export function TagsScreen(): JSX.Element {
  const client = useQueryClient();
  const viewer = useViewer();
  // The role is unknown until `/api/me` answers, and a control is drawn only for a member who may
  // have it: a Viewer is offered nothing it would be refused (`TAG-R07`, `IDN-R12`).
  const mayWrite = viewer.data !== undefined && viewer.data.member.role !== "VIEWER";

  const tags = useQuery({ queryKey: ["tags"], queryFn: readTags });
  const categories = useQuery({ queryKey: ["categories"], queryFn: readCategories });

  const [draft, setDraft] = useState(A_NEW_TAG);
  const [refused, setRefused] = useState<ApiError | null>(null);
  const [open, setOpen] = useState<OpenPanel | null>(null);

  const afterWriting = (): void => {
    setOpen(null);
    void client.invalidateQueries();
  };
  const add = useMutation({
    // `TAG-R04`: the scope the form states is the id of one category, and *Everywhere* is no id at
    // all — a tag is global or tied to exactly one category, and there is no third thing.
    mutationFn: () =>
      createTag({
        name: draft.name,
        color: draft.color,
        category_id: draft.scope === "" ? null : draft.scope,
      }),
    onSuccess: () => {
      setDraft(A_NEW_TAG);
      setRefused(null);
      void client.invalidateQueries();
    },
    onError: (error: unknown) => {
      setRefused(refusalOf(error));
    },
  });

  if (tags.isPending || viewer.isPending) {
    return (
      <Section>
        <span className="sr-only">Loading the tags</span>
        <div className="skeleton h-40" aria-hidden="true" />
      </Section>
    );
  }

  if (tags.error instanceof ApiError) {
    return (
      <div className="flex flex-col gap-6">
        <h1 className="m-0 text-2xl font-semibold">Tags</h1>
        {/* A failed read is one short banner (`docs/amendments/000-vision-plain-words-second-pass.md`
            section 2): the server's own sentence says nothing a member can act on. */}
        <Banner title="Couldn't load tags." tone="alert" />
        <div>
          <Button onClick={() => void tags.refetch()}>Try again</Button>
        </div>
      </div>
    );
  }

  const held = tags.data?.tags ?? [];
  const atTheLimit = held.length >= TAG_LIMIT;
  const globalCount = held.filter((one) => one.category_id === null).length;
  const onTransactions = held.reduce((total, one) => total + one.transactions, 0);
  const scopes = categories.data?.categories ?? [];
  // `TAG-R07`: the column of acts is drawn for a member who may make one, and not at all otherwise.
  const headings = mayWrite
    ? ["Tag", "Scope", "Transactions", "Actions"]
    : ["Tag", "Scope", "Transactions"];

  function submit(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    add.mutate();
  }

  function rowOf(tag: TagRowFacts): JSX.Element {
    return (
      <tr key={tag.id}>
        <td className="border-b border-line p-2">
          <TagPill color={tag.color} name={tag.name} />
        </td>
        <td className="border-b border-line p-2">{scopeWords(tag.category_name)}</td>
        {/* `TAG-R08`: the count a delete is confirmed from, drawn on the row itself. */}
        <td className="money border-b border-line p-2 text-right">{tag.transactions}</td>
        {mayWrite ? (
          <td className="border-b border-line p-2">
            <span className="flex flex-wrap gap-2">
              <Button variant="quiet" onClick={() => setOpen({ kind: "rename", id: tag.id })}>
                Rename
              </Button>
              <Button variant="quiet" onClick={() => setOpen({ kind: "recolor", id: tag.id })}>
                Recolor
              </Button>
              <Button variant="quiet" onClick={() => setOpen({ kind: "delete", id: tag.id })}>
                Delete
              </Button>
            </span>
          </td>
        ) : null}
      </tr>
    );
  }

  /**
   * The open row's panel, drawn as a second row right under its tag, so what it is about is the row
   * above it rather than a panel somewhere else on the page.
   */
  function panels(): JSX.Element[] {
    if (open === null) {
      return [];
    }
    const tag = held.find((one) => one.id === open.id);
    if (tag === undefined) {
      return [];
    }
    return [
      <tr key={`${open.id}-panel`}>
        <td className="border-b border-line bg-surface-high p-4" colSpan={headings.length}>
          {open.kind === "rename" ? <RenamePanel tag={tag} onDone={afterWriting} /> : null}
          {open.kind === "recolor" ? <RecolorPanel tag={tag} onDone={afterWriting} /> : null}
          {open.kind === "delete" ? <DeletePanel tag={tag} onDone={afterWriting} /> : null}
        </td>
      </tr>,
    ];
  }

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div>
        <h1 className="m-0 text-2xl font-semibold">Tags</h1>
        <p className="mt-1 text-sm text-text-muted">
          Words that you put on a transaction. Everyone in the household shares the same list.
        </p>
      </div>

      <Section>
        <Totals>
          <TotalsItem
            label="Tags"
            value={`${String(held.length)} of ${String(TAG_LIMIT)}`}
          />
          <TotalsItem label="Global" value={String(globalCount)} />
          <TotalsItem label="Tied to a category" value={String(held.length - globalCount)} />
          <TotalsItem label="On transactions" value={String(onTransactions)} />
        </Totals>
      </Section>

      {held.length === 0 ? (
        <Section>
          <Placeholder title="No tags yet">
            <p>
              A tag is a word that you put on a transaction. A transaction can have its category and
              many tags. Make a tag here. Then add it on the screen of a transaction.
            </p>
          </Placeholder>
        </Section>
      ) : (
        <Section>
          <table className="w-full min-w-[40rem] border-collapse text-sm">
            <thead>
              <tr className="text-left text-text-muted">
                {headings.map((heading) => (
                  <th scope="col" className="border-b border-line p-2" key={heading}>
                    {heading}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {held.map((tag) => rowOf(tag))}
              {panels()}
            </tbody>
          </table>
          {/* `TAG-R04`: what a rename and a recolour leave alone, said where the two acts are. */}
          <Note>
            A rename and a recolor keep the scope of a tag. The name of a tag does not change when you
            rename its category.
          </Note>
        </Section>
      )}

      {mayWrite ? (
        atTheLimit ? (
          <Section>
            {/* `TAG-R05`: at the limit the act is not offered at all, and the panel says what to do. */}
            <Banner title={`A household holds ${String(TAG_LIMIT)} tags`}>
              Delete a tag that you no longer use before you make another tag.
            </Banner>
          </Section>
        ) : (
          <Section>
            <h2 className="mt-0 mb-4 text-lg font-semibold">New tag</h2>
            {/* Laid out from the top (`items-start`), not from the bottom: the three titles stand on
                one line whatever stands under a control, and every control stands in the band a box
                is (`controlBand`), so the boxes, the swatches and the buttons share one line under
                them — the arrangement the categories screen uses. */}
            <form className="mt-4 flex flex-wrap items-start gap-4" onSubmit={submit}>
              <Field
                label="Name"
                htmlFor="new-name"
                hint="A name has letters, digits, the underscore and the dash. It has 1 to 30 characters. Two tags of one household do not share a name."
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
                label="Scope"
                htmlFor="new-scope"
                hint="A tag of a category can go on a transaction only while the category of that transaction is that category. You set the scope here. It does not change later."
              >
                <select
                  className={inputClass()}
                  id="new-scope"
                  value={draft.scope}
                  onChange={(event) => setDraft({ ...draft, scope: event.target.value })}
                >
                  <option value="">Everywhere — a global tag</option>
                  {scopes.map((one) => (
                    <option key={one.id} value={one.id}>
                      {one.name}
                    </option>
                  ))}
                </select>
              </Field>
              <div className="flex flex-col gap-1">
                <span className="text-sm font-semibold">Color</span>
                <div className={`flex ${controlBand} flex-wrap items-center gap-2`}>
                  <ColorPicker
                    chosen={draft.color}
                    onChoose={(color) => setDraft({ ...draft, color })}
                    label="Color of the new tag"
                  />
                </div>
              </div>
              <div className={`flex ${controlBand} flex-wrap items-center gap-2 pt-6`}>
                <Button type="submit" disabled={add.isPending}>
                  Create the tag
                </Button>
                <Button variant="quiet" onClick={() => setDraft(A_NEW_TAG)}>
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
        )
      ) : (
        <Section>
          {/* `TAG-R07`, `IDN-R12`: a Viewer reads the set and is offered none of the four acts. */}
          <Banner title="You can read the tags, but not change them">
            Your role lets you see the tags of the household and the tags of each transaction.
            Spendle refuses a create, a rename, a recolor and a delete for you.
          </Banner>
        </Section>
      )}
    </div>
  );
}


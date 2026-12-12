/**
 * The Tags row of one transaction: the pills, the picker and the two acts (`TAG-R09` to `TAG-R17`).
 *
 * `docs/mocks/phase-16-tags/transaction-edit.html`, `tags-states.html` and `tags-confirmations.html`
 * are the reference, and the row is drawn where they draw it: the picker between the note and the
 * pills, in the right column of the editor, the pills under it. That is why this module hands back a
 * fragment the form places, and why the picker's own line fills the column with *Add Tag* at its right
 * end. The arrangement is the user's own of 2026-12-12
 * (`docs/amendments/013-tags-a-name-may-hold-spaces.md` section 4).
 *
 * **Two reads, and each is one question.** The pills and the picker are read against the row *as it
 * stands*, which is the rule the add itself is read by: the API decides a tag's scope from the stored
 * row, so a picker that followed a category the form had not saved would offer a tag the act refuses.
 * The confirmation is the one read that names the category the form holds but has not saved
 * (`TAG-R15`, `TAG-S19`), and it is asked only when that category would change — so the editor can
 * ask a member which tags an act would take off without predicting anything.
 *
 * **An added tag applies at once**, which is the mock's own sentence: the picker's press is the act
 * and Save is the member's own fields. So this row owns its two acts, and the editor owns the
 * category.
 *
 * Four states are drawn here because `tags-states.html` draws them: a row carrying none, a Viewer's
 * row, a read on its way and a read that failed. A Viewer is offered nothing that changes the row
 * (`TAG-R10`, `IDN-R12`) — absent rather than disabled, because a control that cannot be used is a
 * lie — and a failed read is one banner with *Try again*, never the server's own sentence
 * (`docs/amendments/000-vision-plain-words-second-pass.md` section 2).
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type JSX } from "react";

import {
  type TagOnATransactionFacts,
  NO_CATEGORY,
  addTagToTransaction,
  readTransactionTags,
  removeTagFromTransaction,
} from "../../lib/api/accounts";
import { ApiError } from "../../lib/api/client";
import { Banner, Button, inputClass } from "../../components/ui/primitives";
import { ConfirmDialog } from "../accounts/ConfirmDialog";
import { TagPill } from "./TagPill";
import { colorWords } from "./wording";

/**
 * `TAG-R04`, `TAG-R09`: the row the tags are on, as this row draws it.
 *
 * The editor hands in the transaction's own facts — its id, the description a removal names, its own
 * category and the word that category is said in — because the picker is read against the row as it
 * stands rather than against the category the form holds.
 */
export type TaggedRow = {
  id: string;
  description: string;
  category_id: string | null;
  category_name: string | null;
};

/**
 * `TAG-R15`: the category a read names — the form's own, or `ACC-R36`'s word for holding none.
 *
 * The word is one function rather than a ternary in two places, because the screen that waits for the
 * read and the row that draws it must ask the same question of the same cache.
 */
export function theCategoryWord(categoryId: string): string {
  return categoryId === "" ? NO_CATEGORY : categoryId;
}

/**
 * `TAG-R09`, `TAG-R13`, `TAG-R15`, `TAG-R17`: one transaction's tags, read once and shared.
 *
 * The key carries the category the read named, so the row's own read and the read a category change is
 * confirmed from are two answers of one route and neither stands for the other. `asked` is false for a
 * read a screen does not need yet, which is how the confirmation's own read waits until the category
 * would really change.
 */
export function transactionTagsKey(transactionId: string, categoryId?: string): (string | undefined)[] {
  return ["transaction-tags", transactionId, categoryId ?? ""];
}

export function useTransactionTags(transactionId: string, categoryId?: string, asked = true) {
  return useQuery({
    queryKey: transactionTagsKey(transactionId, categoryId),
    queryFn: () => readTransactionTags(transactionId, categoryId),
    enabled: asked,
  });
}


/**
 * `TAG-R04`, `TAG-R09`, `TAG-R14`: the pills a row carries, and the removal of one, which asks first.
 *
 * `tags` is nothing while the read has not answered: a row nobody has read is not a row carrying no
 * tags, and *No tags assigned* is a claim about the row rather than about the screen.
 */
export function AssignedTags({
  transactionId,
  description,
  tags,
  mayWrite,
  note = null,
}: {
  transactionId: string;
  description: string;
  tags: TagOnATransactionFacts[] | null;
  mayWrite: boolean;
  /** What this member may do here, where the screen has something to say about it. */
  note?: string | null;
}): JSX.Element {
  const client = useQueryClient();
  const [removing, setRemoving] = useState<TagOnATransactionFacts | null>(null);
  const [refused, setRefused] = useState<ApiError | null>(null);
  const take = useMutation({
    mutationFn: (tag: TagOnATransactionFacts) => removeTagFromTransaction(transactionId, tag.id),
    onSuccess: () => {
      setRemoving(null);
      setRefused(null);
      void client.invalidateQueries({ queryKey: ["transaction-tags", transactionId] });
    },
    onError: (error: unknown) => {
      setRefused(error instanceof ApiError ? error : null);
    },
  });

  const label = `assigned-tags-${transactionId}`;
  return (
    <div className="flex flex-col gap-1">
      <span className="text-sm font-semibold" id={label}>
        Assigned Tags
      </span>
      {tags === null ? null : tags.length === 0 ? (
        <span className="text-sm text-text-muted">No tags assigned</span>
      ) : (
        <div className="flex flex-wrap items-center gap-2" role="list" aria-labelledby={label}>
          {tags.map((one) => (
            <TagPill
              key={one.id}
              color={one.color}
              name={one.name}
              {...(mayWrite ? { onRemove: () => setRemoving(one) } : {})}
            />
          ))}
        </div>
      )}
      {note === null ? null : <span className="text-xs text-text-muted">{note}</span>}
      {removing === null ? null : (
        <ConfirmDialog
          title={`Remove the tag ${removing.name}?`}
          body={`The tag comes off ${description}. Spendle keeps the tag. You can thus put it on another transaction, or put it back on this one.`}
          confirmLabel="Remove the tag"
          confirmSkin="danger"
          refusal={refused === null ? null : refused.message}
          pending={take.isPending}
          onCancel={() => {
            setRemoving(null);
            setRefused(null);
          }}
          onConfirm={() => take.mutate(removing)}
        />
      )}
    </div>
  );
}

/**
 * `TAG-R13`, `TAG-R10`: the tags a member may add, by name and colour, and the act that adds one.
 *
 * The picker's own lines read *Horse (Pink)*: the colour is a word beside the name, because a colour
 * alone names no tag (`TAG-R04`, `SPD-R34`). *Add Tag* waits for a choice, and the hint says which
 * tags this picker holds — the row's own category, which is the scope the act is read by.
 *
 * The line fills the column it stands in: the box takes the room the button leaves, from the left, and
 * the button stands at the right end of the line, which is how `tags.css`'s `.tag-add` draws the pair.
 */
export function TagPicker({
  transactionId,
  offered,
  categoryName,
}: {
  transactionId: string;
  offered: TagOnATransactionFacts[];
  categoryName: string | null;
}): JSX.Element {
  const client = useQueryClient();
  const [chosen, setChosen] = useState("");
  const [refused, setRefused] = useState<ApiError | null>(null);
  const add = useMutation({
    mutationFn: (tagId: string) => addTagToTransaction(transactionId, tagId),
    onSuccess: () => {
      setChosen("");
      setRefused(null);
      // `TAG-R13`: the tag it added leaves the picker, so the row is read again — and the editor's
      // own read of the transaction is refreshed with it, because its answer carries the tags.
      void client.invalidateQueries({ queryKey: ["transaction-tags", transactionId] });
      void client.invalidateQueries({ queryKey: ["transaction", transactionId] });
    },
    onError: (error: unknown) => {
      setRefused(error instanceof ApiError ? error : null);
    },
  });

  const hint =
    chosen === ""
      ? "Add Tag is not available until you choose a tag. A chosen tag applies immediately."
      : categoryName === null
        ? "This picker shows only the global tags. The transaction has no category, and thus no tag of a category is in scope."
        : `The picker shows the global tags and the tags of ${categoryName}. A tag that this transaction already carries is not in the list. An added tag applies immediately.`;

  const id = `tag-picker-${transactionId}`;
  return (
    <div className="flex flex-col gap-1">
      <label className="text-sm font-semibold" htmlFor={id}>
        Tags (optional)
      </label>
      <div className="flex items-stretch gap-2">
        <select
          className={`${inputClass()} min-w-0 flex-1`}
          id={id}
          value={chosen}
          onChange={(event) => setChosen(event.target.value)}
        >
          <option value="">No tag selected</option>
          {offered.map((one) => (
            <option key={one.id} value={one.id}>
              {`${one.name} (${colorWords(one.color)})`}
            </option>
          ))}
        </select>
        <Button onClick={() => add.mutate(chosen)} disabled={chosen === "" || add.isPending}>
          Add Tag
        </Button>
      </div>
      <span className="text-xs text-text-muted">{hint}</span>
      {refused === null ? null : <Banner title={refused.message} tone="alert" />}
    </div>
  );
}

/** `TAG-R17`: a read that failed, said in one banner, with the way to ask for it again. */
export function TagsReadFailed({ onRetry }: { onRetry: () => void }): JSX.Element {
  return (
    <div className="flex flex-col gap-3">
      <Banner title="The tags could not be read">
        Nothing changed. Try again. Spendle reads the tags of this transaction with it.
      </Banner>
      <div>
        <Button onClick={onRetry}>Try again</Button>
      </div>
    </div>
  );
}


/** The words a Viewer reads where a member finds the picker (`tags-states.html`). */
const A_VIEWERS_WORDS =
  "Your role lets you read the tags of a transaction. Spendle refuses an add and a removal for you.";

/**
 * `TAG-R09` to `TAG-R17`: the editor's Tags row, as the two pieces of its right column.
 *
 * The picker comes first and the pills after it, which is the arrangement `transaction-edit.html`
 * draws and the one the editor stacks them in: Note, Tags and *Add Tag*, then Assigned Tags. The
 * picker is not drawn for a Viewer (`TAG-R10`), so a Viewer's column is the note and then the pills,
 * and the pills say what a Viewer may do instead.
 */
export function TagRow({
  row,
  categoryId,
  mayWrite,
  onComingOff,
}: {
  row: TaggedRow;
  /** The category the form holds, which is what the confirmation's own read names (`TAG-R15`). */
  categoryId: string;
  mayWrite: boolean;
  /** `TAG-R15`: the tags an act on the form's category would take off, handed to the editor. */
  onComingOff: (tags: TagOnATransactionFacts[]) => void;
}): JSX.Element {
  // The row as it stands: what it carries, and what may still be put on it (`TAG-R09`, `TAG-R13`).
  const held = useTransactionTags(row.id);
  // `TAG-R15`: what the form's category would take off — asked only when it would change the row's.
  const asked = theCategoryWord(categoryId);
  const change = useTransactionTags(row.id, asked, asked !== (row.category_id ?? ""));

  const comingOff = change.data?.coming_off;
  useEffect(() => {
    onComingOff(comingOff ?? []);
  }, [onComingOff, comingOff]);

  const failed = held.error instanceof ApiError;
  return (
    <>
      {!mayWrite ? null : failed ? (
        <div className="flex flex-col gap-1">
          <TagsReadFailed onRetry={() => void held.refetch()} />
        </div>
      ) : held.data === undefined ? (
        <div className="flex flex-col gap-1">
          <span className="text-sm font-semibold">Tags (optional)</span>
          <span className="sr-only">Loading the tags</span>
          <div className="skeleton h-10" aria-hidden="true" />
        </div>
      ) : (
        <TagPicker
          transactionId={row.id}
          offered={held.data.addable}
          categoryName={row.category_name}
        />
      )}
      <AssignedTags
        transactionId={row.id}
        description={row.description}
        tags={failed ? null : (held.data?.tags ?? null)}
        mayWrite={mayWrite}
        note={mayWrite ? null : A_VIEWERS_WORDS}
      />
    </>
  );
}


# An amendment to `013-tags.md`: a tag's name may hold spaces, and the editor's Tags column

**Status: approved by the user on 2026-12-12 and applied to `specs/013-tags.md` in the same change
that implements it.** `TAG-R02` and `TAG-S02` are re-worded. The number of scenarios does not move
(465). The behaviour is recorded as **D59** in `PLAN.md`. D58 keeps its words as the record of what
phase 16 built.

## The request, in the user's own words

> * Expand tag name rules to allow spaces. Update descriptions that explain what is allowed in the tag
>   name to include spaces.
> * On the "Edit a transaction" page, move the "Tags (optional)" section to the right column between
>   the "Note (optional)" and "Assigned Tags" section. This shifts "Leave out of reports" up a little
>   in the left column so it is directly below "Category (optional)".
> * Make "Tags (optional)" fill the row in the right column with the "Add Tag" button right justified
>   in the right column and the dropbox for tags taking the rest of the row left justified in the
>   right column.

## 1. The one reading the request did not settle

The request does not say what a run of spaces means. Three readings were offered on 2026-12-12, and
the user chose the first:

- **Taken: one space between two words.** A name may hold a space, and two spaces in a row are
  refused with a sentence of their own. Thus *Take out* and *Take  out* can never be two tags that
  read the same in a picker. A tab and a newline are still refused, and the space around a name is
  still removed before it is checked (as it always was).
- Not taken: a run of spaces quietly made one space.
- Not taken: any number of spaces inside a name.

The comparison is still without regard to case, so *Take out* and *take out* are one name. *Takeout*
and *Take out* are two names, because a space is a character of the name.

## 2. What is amended

```diff
- - **TAG-R02** A tag's name SHALL be 1 to 30 characters, SHALL hold only the letters `A` to `Z` and `a`
-   to `z`, the digits `0` to `9`, the underscore and the dash, and SHALL be unique within the household
-   without regard to case.
+ - **TAG-R02** A tag's name SHALL be 1 to 30 characters once the space around it is removed, SHALL hold
+   only the letters `A` to `Z` and `a` to `z`, the digits `0` to `9`, the underscore, the dash and the
+   space, SHALL NOT hold two spaces in a row, and SHALL be unique within the household without regard
+   to case. *(Spaces added on 2026-12-12: `docs/amendments/013-tags-a-name-may-hold-spaces.md`.)*
```

```diff
- - **TAG-S02** *(R02)* GIVEN a tag named `horse`, WHEN another is created as `Horse`, THEN it is
-   refused; WHEN one is created as `horse-2` or `horse_2`, THEN it is created; and WHEN one is created
-   as `hors e` or `horse!`, THEN each is refused.
+ - **TAG-S02** *(R02)* GIVEN a tag named `horse`, WHEN another is created as `Horse`, THEN it is
+   refused; WHEN one is created as `horse-2`, `horse_2` or `horse 2`, THEN it is created; WHEN one is
+   created as `horse  2` (two spaces), THEN it is refused; and WHEN one is created as `horse!` or
+   with a tab in it, THEN each is refused.
```

## 3. Where the rule is held, and what each place now says

- **The domain** (`spendle.tags.domain.tags.check_tag_name`) refuses a character outside the five
  kinds with `invalid_tag_name_characters`, and two spaces in a row with a new refusal,
  `invalid_tag_name_spacing`. Both are kinds of `invalid_tag_name`, so a form marks the same field.
- **The database** check `ck_tags_name_shape` is the same rule written as SQL: words of the four
  kinds joined by one space, and 1 to 30 characters. Revision `0026_tag_names_with_spaces` drops the
  old check and creates the new one. Every name the old check allowed is allowed by the new one, so no
  row changes. `0025_tags` is not edited, and a downgrade is refused (`OPS-R08`).
- **The words a member reads.** The Tags screen's hint and the refusal now name spaces, and the new
  refusal says *A tag name has one space between two words.*

## 4. The editor's Tags column (no requirement changes)

`TAG-R13` says which tags the picker offers and how. It does not say where the picker is drawn, so the
layout is a change of the approved mocks, not of the spec. The editor of an existing transaction is
now two columns:

| Left column | Right column |
|---|---|
| Payee (optional) | Note (optional) |
| Category (optional) | Tags (optional) — the picker, with *Add Tag* at the right end |
| Leave out of reports | Assigned Tags |

The picker fills the width of the right column, and *Add Tag* is at its right end. A Viewer is not
offered the picker (`TAG-R10`), so a Viewer's right column is Note, then Assigned Tags. At a phone
width the left column comes first and the right column follows it. The form that adds a new
transaction carries no tags and is not changed.

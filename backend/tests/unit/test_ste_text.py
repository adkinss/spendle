"""The mock sheet's own style check: what it reads, and what it must not miss.

The check is `tests.support.ste_text`, and `scripts/check-ste-text.sh` runs it over the folder whose
words were rewritten to ASD-STE100: `docs/mocks/phase-16-tags/` (phase 16, slice 16.1, second half).
This file holds two things.

**The reader.** A page is read with the standard library's HTML parser, and not with a pattern
over one line, because such a pattern misses every sentence that wraps onto lines of its own:
that is how the sentence D60 added went unread, and how seven real problems sat hidden in the
folder. Each case below is one of the shapes the old reader got wrong: a wrapped sentence, a
sentence broken by inline markup, an attribute on a tag that wraps, a comment or a code block that
is not prose, and a sentence over the word limit that wraps.

**The guard.** The last two cases run the check over the real folder and ask for no problems; they
also hold the check to its own reach: a reader that finds nothing reads nothing, so it must read
the folder's sentences and find the sentence D60 added among them. The guard is in the gate
because it is a pytest case, and the gate runs pytest.
"""

from __future__ import annotations

from pathlib import Path

from tests.support.ste_text import MOCKS, pieces_of_page, problems_in_folder

# A sentence that wraps onto a line of its own: the shape the line-by-line reader could not see. The
# passive it holds is on the second line.
A_WRAPPED_SENTENCE = """<!doctype html>
<html lang="en">
  <body>
    <p class="field__hint">
      The parts must add up to the transaction exactly; a part that is a minor unit out is
      refused.
    </p>
  </body>
</html>
"""

# One sentence with a word of it inside the markup: read as fragments, the words either side of the
# markup lose their place in it.
A_SENTENCE_WITH_MARKUP = """<!doctype html>
<html lang="en">
  <body>
    <p class="field__hint">The tag stays, and the row <strong>is left</strong> as it is.</p>
  </body>
</html>
"""

# An attribute whose tag wraps onto lines of its own, which the line-by-line reader also missed.
A_WRAPPED_ATTRIBUTE = """<!doctype html>
<html lang="en">
  <body>
    <button
      class="button"
      type="button"
      title="The row is left as it is."
    >Save</button>
  </body>
</html>
"""

# What a member does not read: a comment, a stylesheet, a script, and a block that holds code
# rather than prose. The export page's `<code>` block is a table of a file's columns, which is not
# a sentence.
NOT_PROSE = """<!doctype html>
<html lang="en">
  <head>
    <style>
      .x { content: "the row is left as it is"; }
    </style>
  </head>
  <body>
    <!-- the row is left as it is -->
    <p class="caption">A caption a member reads.</p>
    <code>id   the tag's own id
  name the name a member sees and edits
  note the row is left as it is</code>
    <pre>a part that is a minor unit out is refused</pre>
    <script>
      const note = "the row is left as it is";
    </script>
  </body>
</html>
"""

# One sentence of twenty-six words, wrapped: over the twenty-five-word limit a description is
# held to.
OVER_THE_WORD_LIMIT = """<!doctype html>
<html lang="en">
  <body>
    <p class="field__hint">
      A sentence that a member reads on this page, written out long enough to run past the limit
      that the rules set for one description here.
    </p>
  </body>
</html>
"""

A_CLEAN_PAGE = """<!doctype html>
<html lang="en">
  <body>
    <p class="field__hint">Spendle reads the tags of this transaction with it.</p>
  </body>
</html>
"""


def a_folder(tmp_path: Path, **pages: str) -> Path:
    """A mock folder with the pages a case is about, so the check is pointed at fixtures."""
    folder = tmp_path / "phase-16-tags"
    folder.mkdir()
    for name, source in pages.items():
        (folder / f"{name}.html").write_text(source, encoding="utf-8")
    return folder


def test_a_sentence_that_wraps_onto_its_own_lines_is_read(tmp_path: Path) -> None:
    """The sentence D60 added went unread because its `>` and `<` were on other lines."""
    folder = a_folder(tmp_path, wrapped=A_WRAPPED_SENTENCE)

    found = problems_in_folder(folder)

    assert len(found) == 1, found
    # The line the sentence starts on, so a reader opens the right line of the page.
    assert found[0].startswith("wrapped.html:5: "), found
    assert "passive 'is refused'" in found[0], found


def test_a_sentence_broken_by_markup_is_read_as_one_sentence(tmp_path: Path) -> None:
    """Text either side of a `<strong>` is one sentence, and the finding names the whole of it."""
    folder = a_folder(tmp_path, marked=A_SENTENCE_WITH_MARKUP)

    found = problems_in_folder(folder)

    assert len(found) == 1, found
    assert found[0].endswith(": The tag stays, and the row is left as it is."), found


def test_an_attribute_is_read_when_its_tag_wraps_onto_lines(tmp_path: Path) -> None:
    """A `title` on a tag that wraps is still words a member reads.

    It is reported with the line the tag starts on, because the parser gives no finer place than
    that; the tag is what a writer opens to find the attribute.
    """
    folder = a_folder(tmp_path, attribute=A_WRAPPED_ATTRIBUTE)

    found = problems_in_folder(folder)

    assert len(found) == 1, found
    assert found[0].startswith("attribute.html:4: "), found
    assert "The row is left as it is." in found[0], found


def test_a_comment_a_style_a_script_and_a_code_block_are_not_read(tmp_path: Path) -> None:
    """Four blocks a member does not read as prose: none of their words is a sentence to check."""
    folder = a_folder(tmp_path, notprose=NOT_PROSE)

    assert problems_in_folder(folder) == []


def test_a_wrapped_sentence_over_the_word_limit_is_reported(tmp_path: Path) -> None:
    """The limit is the sentence's own, so wrapping the words does not shorten it."""
    folder = a_folder(tmp_path, long=OVER_THE_WORD_LIMIT)

    found = problems_in_folder(folder)

    assert len(found) == 1, found
    assert "26 words" in found[0], found


def test_a_folder_with_nothing_wrong_says_so(tmp_path: Path) -> None:
    """A clean folder is no problems, and that is the whole of what the check answers with."""
    folder = a_folder(tmp_path, clean=A_CLEAN_PAGE)

    assert problems_in_folder(folder) == []


def test_the_phase_16_sheet_is_read_with_no_problems() -> None:
    """The guard: every sentence a member can read in the folder these rules were written for.

    A problem here is a sentence of the sheet that ASD-STE100 does not allow, and the list names the
    page and the line to open.
    """
    found = problems_in_folder(MOCKS)

    assert not found, "\n".join(found)


def test_the_check_reads_the_pages_it_claims_to_read() -> None:
    """A reader with nothing to read passes for the wrong reason, so it is held to its own reach."""
    pages = sorted(MOCKS.glob("*.html"))
    read = [piece for page in pages for piece in pieces_of_page(page)]

    assert len(pages) >= 11, len(pages)
    assert len(read) > 600, len(read)
    assert any("Your bank gives the posted date" in piece.text for piece in read), (
        "the sentence D60 added is not among the pieces the check reads"
    )

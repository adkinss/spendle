"""Every sentence the API says, held to section 6 of the plain-words amendment.

`docs/amendments/000-vision-plain-words-second-pass.md` section 7 asks for two guards before any of
the wording it approves is written. The first is `frontend/src/test/visibleText.ts`, which reads a
mounted screen. This is the second, and it reads sources rather than running them: a message is a
literal in the file that raises it, and no run reaches every refusal a household can meet.

Two things are held here, and they are deliberately different sizes.

**A sentence a refusal carries** -- the argument of an error the domain raises, and the five
sentences `sync/domain/states.py` keeps for a connection's state -- starts with a capital, ends with
`.`, `!` or `?`, names no rule or scenario, quotes no raw code and uses none of section 6's
engineering words.

**Everything else a member can read in these modules** -- a label of a check, the words a pill is
drawn with, a clause a sentence is composed from, the README an export carries -- is not required to
be a sentence, because section 6 keeps the due-soon words as they are and a pill is not a sentence.
It is still required to name no rule or scenario and to use no engineering word, because section 7's
promise is about the screen rather than about the sentence: nothing a member reads may carry a rule
number again.

**The mocks, the same way.** Every page of the folders section 8 redraws is read with its comments,
`<style>` and `<script>` bodies stripped -- the way `test_tokens.py` reads a mock's -- and a rule or
scenario number in a text node, or in a `title`, `aria-label`, `placeholder` or `alt` attribute,
fails. The comments of a mock are the engineering record and are untouched.

**The specs are the source of the families.** The pattern is built from the codes the specs really
define, so an ordinary hyphenated word is not caught, and the screens' own guard watches the same
list.

**Two exemptions and one scope, each named with its reason**, because a guard that read everything
it could reach would demand sentences no slice of this pass writes: the checks that raise
`ValueError` or `TypeError` for a programmer's mistake, which section 6 keeps; the sentences only
whoever starts the application or runs its commands reads, which no screen shows; and the areas and
mock folders this pass does not reach, which section 8 and section 9 name.
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Final

import pytest

from tests.support.environment import REPO_ROOT

SPECS = REPO_ROOT / "specs"
SRC = REPO_ROOT / "backend" / "src" / "spendle"
MOCKS = REPO_ROOT / "docs" / "mocks"
SCREENS_GUARD = REPO_ROOT / "frontend" / "src" / "test" / "visibleText.ts"

#: The areas section 9's slices reach, one case apiece: the bills (15.1), the forecast's and the
#: insights' server text (15.2), the identity, operations and narration text (15.3) and the
#: connections', categories' and shared text (15.4). No other area of `spendle/` is read.
#:
#: The tags area (16.2) is here as well, and it is not one of section 9's slices: it is a new area
#: whose every sentence was written after the pass, in the plain words this amendment asks for and
#: then in ASD-STE100, which is stricter. Holding it to the same guard costs nothing and is the
#: promise section 7 makes about the screen, so a tag refusal is read from the day it is written.
REACHED: Final = (
    "bills",
    "forecast",
    "insights",
    "identity",
    "operations",
    "narration",
    "categories",
    "sync",
    "shared",
    "tags",
)

#: The areas this pass does not reach, and section 8's own reason: its screens are the bills, the
#: forecast's and the insights' detail pages and settings, so the sentences behind an accounts or a
#: dashboard screen keep their words until the pass that reaches one.
NOT_REACHED: Final = ("accounts", "dashboard")

#: The mock folders whose every page is read below: section 8's eight, and phase 16's tags sheet,
#: which is written in the same plain words and carries no rule number in its visible text. The five
#: folders after it (`phase-17` to `phase-21`) are here for the same reason: each is a change of its
#: own, each is written in the plain words the later passes ask for, and each keeps its rule numbers
#: in its comments, where this reader strips them.
DRAWN_MOCKS: Final = (
    "phase-01-identity",
    "phase-03-simplefin",
    "phase-04-categories",
    "phase-05-bills",
    "phase-06-forecast",
    "phase-07-insights",
    "phase-09-operations",
    "phase-10-narration",
    "phase-16-tags",
    "phase-17-filters-and-tables",
    "phase-18-review-rows-and-list-columns",
    "phase-19-review-bar-tags-and-uncategorized",
    "phase-20-confirmations-and-icon-acts",
    "phase-21-connections",
    "phase-22-paid-through",
    "phase-23-paypal",
    "phase-24-venmo",
    "phase-25-wallet-mapping",
    "phase-27-plaid",
)

#: The folders section 8 leaves alone. `phase-12` and `phase-14` carry rule numbers in their own
#: visible text, which this pass does not move because section 8 says their pages do not move. The
#: next pass that redraws them deletes them from here, and this test then reads them too.
UNMOVED_MOCKS: Final = (
    "phase-00-foundation",
    "phase-02-accounts",
    "phase-08-dashboard",
    "phase-11-shell-header",
    "phase-12-not-signed-in",
    "phase-13-accounts-destination",
    "phase-14-getting-started",
)

#: Section 6's engineering words: the whole of what a refusal may not use. A clause a label is
#: composed from may not use them either.
ENGINEERING: Final = (
    "minor units",
    "nought",
    "per cent",
    "this instance",
    "claim address",
    "Access URL",
    "payload",
)

#: The families of rule and scenario number the specs really define (`BIL-R10`, `SPD-S35`), read out
#: of them rather than written down here, so an ordinary hyphenated word is never caught and a
#: family added by a later spec is guarded the day it is written.
SPEC_FAMILIES: Final = frozenset(
    match.group(1)
    for path in sorted(SPECS.glob("*.md"))
    for match in re.finditer(r"\b([A-Z]{2,5})-[RS]\d{2}\b", path.read_text(encoding="utf-8"))
)
SPEC_NUMBER: Final = re.compile(r"\b(?:" + "|".join(sorted(SPEC_FAMILIES)) + r")-[RS]\d{2}\b")

#: A `{value!r}`, a `{state.value}` or a `{role.value}`: a code printed as the API holds it, rather
#: than the word a member reads it as. A value the member typed is quoted as they typed it, which is
#: section 6's own rule and is not this pattern.
RAW_CODE: Final = re.compile(
    r"\{[^{}]*\.value[^{}]*\}"
    r"|\{(?:value|state|role|kind|cadence|test|status|origin|mode|what)!r\}"
)

#: A literal that reads as prose rather than as a key, a value or a column name.
PROSE: Final = re.compile(r"[A-Za-z]{2,} [A-Za-z]")

#: The sentences no screen shows, held to the spec-number and engineering-word rules and to nothing
#: else, because only whoever starts the application or runs its commands reads them. Section 6's
#: second group is this one, and each line says what the module says and to whom. Two more groups of
#: that kind are outside this list because they are outside the collection: the backup and database
#: log lines are the adapters', and the sentence a start refuses with about the schema revision is
#: returned by `operations/domain/migrations.py` as a string rather than handed to an error.
OPERATOR_ONLY: Final = {
    "operations/domain/roles.py": "what the command-line helper says when it names no user",
    "operations/domain/settings.py": "what a start says about a setting of `.env.example`",
    "shared/domain/pagination.py": "the window a page is taken with, which the API has checked",
}

COMMENT: Final = re.compile(r"<!--.*?-->", re.DOTALL)
STYLE: Final = re.compile(r"<style\b.*?</style>", re.DOTALL | re.IGNORECASE)
SCRIPT: Final = re.compile(r"<script\b.*?</script>", re.DOTALL | re.IGNORECASE)
TAG: Final = re.compile(r"<[^>]+>")
ATTRIBUTE: Final = re.compile(
    r'\b(title|aria-label|placeholder|alt)\s*=\s*"([^"]*)"', re.IGNORECASE
)


def error_class_names() -> frozenset[str]:
    """Every refusal the application raises by name, read from the modules that define them."""
    names = {
        "SpendleError",
        "ValidationFailed",
        "NotFound",
        "Conflict",
        "Forbidden",
        "Unauthenticated",
        "UnsafeRequest",
        "ExternalFailure",
        "CredentialUnreadable",
    }
    for path in sorted(SRC.glob("*/*/errors.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ClassDef):
                names.add(node.name)
    return frozenset(names)


ERROR_CLASSES: Final = error_class_names()


def held_modules(area: str) -> tuple[Path, ...]:
    """The modules section 7 names: an area's domain and api layers, and the shared domain."""
    folders = (
        (SRC / "shared" / "domain",)
        if area == "shared"
        else (SRC / area / "domain", SRC / area / "api")
    )
    return tuple(
        path
        for folder in folders
        if folder.is_dir()
        for path in sorted(folder.glob("*.py"))
        if path.name != "__init__.py"
    )


@dataclass(frozen=True)
class Reading:
    """One piece of text a member can read, and where it is."""

    #: `bills/domain/errors.py:264`, which is how a failure names the line to open.
    where: str
    #: What the text says, with each interpolation shown as `{...}`.
    text: str
    #: True for the sentence a refusal carries, which section 6 requires to be a whole sentence.
    is_message: bool

    def faults(self, *, as_a_message: bool) -> list[str]:
        """What section 6 forbids in this text, each as a phrase a failure can be read from."""
        found: list[str] = []
        if as_a_message:
            if not self.text[:1].isupper():
                found.append("it does not start with a capital letter")
            if self.text[-1:] not in ".!?":
                found.append("it does not end with a full stop")
            if RAW_CODE.search(self.text):
                found.append("it quotes a code as the API holds it")
        if SPEC_NUMBER.search(self.text):
            found.append("it names a rule or a scenario")
        for word in ENGINEERING:
            if word.lower() in self.text.lower():
                found.append(f"it says {word!r}")
        return found


def docstrings(tree: ast.AST) -> set[int]:
    """The docstring nodes of a module, which are the engineering record rather than a message."""
    found: set[int] = set()
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        first = node.body[0] if node.body else None
        if not (isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant)):
            continue
        if isinstance(first.value.value, str):
            found.add(id(first.value))
    return found


def guards(tree: ast.AST) -> set[int]:
    """The literals of a `raise ValueError` or a `raise TypeError`: a programmer's mistake."""
    found: set[int] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Raise) or not isinstance(node.exc, ast.Call):
            continue
        func = node.exc.func
        if isinstance(func, ast.Name) and func.id in {"ValueError", "TypeError"}:
            found.update(id(inner) for inner in ast.walk(node.exc))
    return found


def said_here(node: ast.AST) -> str:
    """What a literal says on its own, with every interpolation left out."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(
            piece.value
            for piece in node.values
            if isinstance(piece, ast.Constant) and isinstance(piece.value, str)
        )
    return ""


def reads_as(node: ast.AST) -> str:
    """What a message reads as, with each interpolation written out so a raw code can be seen."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        written = ""
        for piece in node.values:
            if isinstance(piece, ast.Constant) and isinstance(piece.value, str):
                written += piece.value
            else:
                written += "{" + ast.unparse(piece) + "}"
        return written
    return ""


def callee_name(call: ast.Call) -> str:
    """The name a call goes by, with an error class's own `super().__init__` named as itself."""
    func = call.func
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return "super().__init__" if func.attr == "__init__" else func.attr
    return ""


def message_nodes(tree: ast.AST, *, in_errors: bool) -> set[int]:
    """The literals a module says a message with: a refusal's argument, and a state's meaning."""
    found: set[int] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = callee_name(node)
        if not ((name == "super().__init__" and in_errors) or name in ERROR_CLASSES):
            continue
        for argument in [*node.args, *[keyword.value for keyword in node.keywords]]:
            if isinstance(argument, (ast.Constant, ast.JoinedStr)):
                found.add(id(argument))
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign) or not isinstance(node.value, ast.Dict):
            continue
        if any(isinstance(target, ast.Name) and target.id == "MEANING" for target in node.targets):
            found.update(id(value) for value in node.value.values if value is not None)
    return found


def readings(path: Path) -> list[Reading]:
    """Every piece of text a member can read in one module, and which of them is a sentence."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    record = docstrings(tree) | guards(tree)
    messages = message_nodes(tree, in_errors=path.name == "errors.py")
    pieces = {
        id(piece)
        for node in ast.walk(tree)
        if isinstance(node, ast.JoinedStr)
        for piece in node.values
    }
    where = path.relative_to(SRC).as_posix()
    found: list[Reading] = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Constant, ast.JoinedStr)):
            continue
        if isinstance(node, ast.Constant) and not isinstance(node.value, str):
            continue
        if id(node) in record or id(node) in pieces:
            continue
        if not PROSE.search(said_here(node)):
            continue
        found.append(
            Reading(
                where=f"{where}:{node.lineno}",
                text=reads_as(node),
                is_message=id(node) in messages,
            )
        )
    return sorted(found, key=lambda reading: int(reading.where.rsplit(":", 1)[1]))


def readable_on_a_page(path: Path) -> list[tuple[str, str]]:
    """What a reader sees of a mock: its text, and the four attributes a screen reader reads."""
    html = COMMENT.sub(" ", path.read_text(encoding="utf-8"))
    html = STYLE.sub(" ", SCRIPT.sub(" ", html))
    return [
        ("the text on the page", TAG.sub("\n", html)),
        *(
            (f"the {match.group(1)} attribute of an element", match.group(2))
            for match in ATTRIBUTE.finditer(html)
        ),
    ]


def faults_in(area: str) -> list[str]:
    """Every fault of section 6 in one area, each naming the line a reader should open."""
    found: list[str] = []
    for path in held_modules(area):
        for reading in readings(path):
            exempt = reading.where.rsplit(":", 1)[0] in OPERATOR_ONLY
            found += [
                f"{reading.where}: {fault}: {reading.text!r}"
                for fault in reading.faults(as_a_message=reading.is_message and not exempt)
            ]
    return found


@pytest.mark.parametrize("area", REACHED)
def test_the_sentences_of_an_area_are_plain(area: str) -> None:
    """Section 6, one area a case: the bills turn green in slice 15.1 and the rest in theirs."""
    faults = faults_in(area)
    assert not faults, "\n".join(faults)


def test_the_areas_this_pass_does_not_reach_are_the_two_section_9_leaves_out() -> None:
    """A pass that redraws ten screens holds ten screens' worth of sentences, and no more.

    Section 9's slices name the bills, the forecast's and the insights' text, the identity,
    operations and narration text, and the connections', categories' and shared text. The accounts
    and dashboard areas are not among them, so their own refusals keep their words -- several of
    them print a raw `{value!r}` -- until the pass that reaches one of their screens. Naming them
    here is what stops this guard reading them by accident, and it is the line a later pass deletes.
    """
    every = {path.name for path in SRC.iterdir() if (path / "domain").is_dir()}
    assert set(REACHED).isdisjoint(NOT_REACHED)
    assert every - set(REACHED) == set(NOT_REACHED)


def test_the_exemptions_are_exactly_the_modules_whose_sentences_would_fail() -> None:
    """An exemption that has gone stale is a rule nobody is holding, so every line has to earn it.

    Rewrite one of these sentences and this case says which line to delete; the sentences of the
    areas this pass reaches do not earn one at all, and are the failures its slices work through.
    """
    would_fail = {
        path.relative_to(SRC).as_posix()
        for area in REACHED
        for path in held_modules(area)
        if any(
            reading.is_message and reading.faults(as_a_message=True) for reading in readings(path)
        )
    }
    stale = set(OPERATOR_ONLY) - would_fail
    assert not stale, "\n".join(
        f"{name} is exempt from the sentence rule and no longer needs to be: {OPERATOR_ONLY[name]}"
        for name in sorted(stale)
    )


def test_no_page_of_a_redrawn_mock_carries_a_rule_or_a_scenario() -> None:
    """Section 7's third reading: not one page of the eight redrawn folders names a rule."""
    faults: list[str] = []
    for folder in DRAWN_MOCKS:
        for path in sorted((MOCKS / folder).glob("*.html")):
            for where, text in readable_on_a_page(path):
                for found in SPEC_NUMBER.finditer(text):
                    faults.append(f"{path.relative_to(REPO_ROOT)} {where}: {found.group(0)}")
    assert not faults, "\n".join(faults)


def test_the_mock_folders_this_pass_does_not_move_are_the_seven_section_8_names() -> None:
    """`phase-12` and `phase-14` carry rule numbers in their own visible notes, which section 8 says
    this pass does not move. When a pass redraws them it deletes them from here, and this guard then
    reads them too."""
    every = {path.name for path in MOCKS.glob("phase-*") if path.is_dir()}
    assert set(DRAWN_MOCKS).isdisjoint(UNMOVED_MOCKS)
    assert every - set(DRAWN_MOCKS) == set(UNMOVED_MOCKS)


def test_the_screens_guard_watches_the_families_the_specs_define() -> None:
    """`visibleText.ts` builds its pattern from this test's own list, so a new family is caught."""
    source = SCREENS_GUARD.read_text(encoding="utf-8")
    declared = re.search(r"export const SPEC_FAMILIES = \[(.*?)\] as const;", source, re.DOTALL)
    assert declared, "visibleText.ts no longer declares SPEC_FAMILIES as a list of literals"
    watched = frozenset(re.findall(r'"([A-Z]+)"', declared.group(1)))
    assert watched == SPEC_FAMILIES, sorted(watched ^ SPEC_FAMILIES)


def test_the_guard_reads_what_it_says_it_reads() -> None:
    """A guard with nothing to read passes for the wrong reason, so it is held to its own reach."""
    said = [
        reading for area in REACHED for path in held_modules(area) for reading in readings(path)
    ]
    pages = [path for folder in DRAWN_MOCKS for path in (MOCKS / folder).glob("*.html")]
    assert len(SPEC_FAMILIES) >= 12, sorted(SPEC_FAMILIES)
    assert len(said) > 80, len(said)
    assert len(pages) > 50, len(pages)

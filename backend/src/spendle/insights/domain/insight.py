"""The vocabulary of a finding and of the insight it becomes: `INS-R01` to `INS-R05`.

A rule answers with `Finding`s — its rule, its severity, its confidence and the measure that
confidence came from, one sentence, the rows it rests on, the key that identifies it and its
estimate — and the engine turns those into the `Insight`s a household keeps. Everything a
finding says about itself is built from its own evidence: a sentence is a `Sentence` of
pieces, each piece either words, one of the rows, or a `Figure` worked out from them, so
`INS-R03`'s "the figures in the explanation are those of its evidence" is a fact about how a
sentence is made rather than a promise about how it was written.

**A sentence names what was spent, never a minus.** The rows carry signed amounts (`SPD-R03`),
and the tables behind a finding draw them as they are stored; a sentence reads a figure as
what was spent, or how far above, so a piece renders the magnitude. The approved folder's
cards read that way: "Shopping is $400.00 in the first 16 days of December, $100.00 above its
three-month baseline".

**An estimate is a saving, so it is positive.** `INS-R04` makes an estimate a whole number of
minor units a month and has it labelled an estimate rather than money already saved
(`SPD-R23`), and `INS-R29` sums those monthly estimates. `INS-R18`'s second payment is not a
monthly rate at all, so an estimate carries the period it is for — the approved folder's
reading of the one question `007` leaves open on that.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum

from spendle.shared.domain.money import Money, sum_money
from spendle.shared.domain.timezone import YearMonth


class RuleName(StrEnum):
    """`INS-R06`, `007` section 3.3: the six rules of version 1, named as the spec names them."""

    PRICE_INCREASED = "PRICE_INCREASED"
    DUPLICATE_SUBSCRIPTION = "DUPLICATE_SUBSCRIPTION"
    CATEGORY_ABOVE_USUAL = "CATEGORY_ABOVE_USUAL"
    BILL_EARLIER_OR_EXTRA = "BILL_EARLIER_OR_EXTRA"
    NEW_REPEATING_CHARGE = "NEW_REPEATING_CHARGE"
    BANK_FEES = "BANK_FEES"


class Severity(StrEnum):
    """`INS-R01`: the three severities of a finding, as the spec names them."""

    INFO = "INFO"
    WARNING = "WARNING"
    ALERT = "ALERT"

    @property
    def rank(self) -> int:
        """`INS-R27`: alerts first, then warnings, then info, which is the list's order."""
        return _SEVERITY_RANKS[self]

    @property
    def in_words(self) -> str:
        """`INS-R31`, `SPD-R34`: the severity as a person reads it, never a colour on its own."""
        return _SEVERITY_WORDS[self]


_SEVERITY_RANKS: dict[Severity, int] = {Severity.INFO: 0, Severity.WARNING: 1, Severity.ALERT: 2}

#: `INS-R31`, `INS-S34`: the three words a screen prints for the three severities. The approved
#: `docs/mocks/phase-07-insights/insights.html` draws exactly these inside its pills; the glyph and
#: the card's edge beside them are the approved sheet's own.
_SEVERITY_WORDS: dict[Severity, str] = {
    Severity.INFO: "Info",
    Severity.WARNING: "Warning",
    Severity.ALERT: "Alert",
}


class Confidence(StrEnum):
    """`INS-R05`: how sure a rule is. The measure it came from is printed beside it (`INS-R31`)."""

    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"

    @property
    def rank(self) -> int:
        """`INS-S05`: the higher the rank, the surer the rule that answered with this finding."""
        return _CONFIDENCE_RANKS[self]


_CONFIDENCE_RANKS: dict[Confidence, int] = {
    Confidence.LOW: 0,
    Confidence.MEDIUM: 1,
    Confidence.HIGH: 2,
}


class EvidenceKind(StrEnum):
    """`INS-R02`: the three kinds of row a finding may rest on."""

    TRANSACTION = "TRANSACTION"
    BILL = "BILL"
    MONTH = "MONTH"


@dataclass(frozen=True)
class Evidence:
    """`INS-R02`: one row an insight rests on, resolvable to the thing it names.

    `reference` is what a read resolves the row by — a transaction's or a bill's id, and a
    month as `2026-09` — and `label` is how the row is named to a person. `amount` is the
    row's own amount, signed as it is stored (`SPD-R03`), and `on` is the date it sits on
    where it has one.
    """

    kind: EvidenceKind
    reference: str
    label: str
    amount: Money
    on: date | None = None

    @property
    def reads_as(self) -> str:
        """`INS-R03`: the row as a sentence names it — its amount as what was spent."""
        return abs(self.amount).format()

    @property
    def fingerprint(self) -> str:
        """`INS-R11`: what this row contributes to whether the finding's evidence has changed."""
        return "|".join(
            [self.kind.value, self.reference, str(self.amount.minor_units), str(self.on)]
        )


def transaction_evidence(*, transaction_id: str, label: str, on: date, amount: Money) -> Evidence:
    """`INS-R02`: one transaction as the row a finding names it by."""
    return Evidence(
        kind=EvidenceKind.TRANSACTION, reference=transaction_id, label=label, amount=amount, on=on
    )


def bill_evidence(*, bill_id: str, label: str, amount: Money) -> Evidence:
    """`INS-R02`: one bill as the row a finding names it by, which is what `INS-R15` and R16
    cite."""
    return Evidence(kind=EvidenceKind.BILL, reference=bill_id, label=label, amount=amount)


def month_evidence(*, month: YearMonth, amount: Money) -> Evidence:
    """`INS-R02`, `INS-R17`: one month as the row a finding names it by, a baseline's month being
    one."""
    return Evidence(kind=EvidenceKind.MONTH, reference=str(month), label=str(month), amount=amount)


@dataclass(frozen=True)
class Figure:
    """`INS-R03`, `INS-R04`: a figure a sentence names, with the rows it is worked out from.

    This is how a sentence keeps its own arithmetic honest: what a sentence prints is either
    one of the finding's rows or a figure built out of them, and the engine checks that before
    it raises anything at all (`INS-R02`, `INS-R03`).
    """

    amount: Money
    from_evidence: tuple[Evidence, ...]

    @property
    def reads_as(self) -> str:
        """`INS-R03`: a figure is read as what was spent, never as a minus (`SPD-R03`,
        `SPD-R08`)."""
        return abs(self.amount).format()


def total_of(evidence: Sequence[Evidence]) -> Figure:
    """`INS-R17`, `INS-R18`: what a set of rows comes to, by the rows' own arithmetic
    (`SPD-R36`)."""
    return Figure(amount=sum_money(one.amount for one in evidence), from_evidence=tuple(evidence))


def average_of(evidence: Sequence[Evidence]) -> Figure:
    """`INS-R17`: the rows' average, in whole minor units, the half rounded away from zero.

    `SPD-R02`'s rounding is the one a parsed amount gets, and a baseline is a figure a member
    reads rather than a fraction kept in a column. There is no average of nothing, so a caller
    with no rows has a finding to drop rather than a figure to print (`INS-R06`).
    """
    if not evidence:
        raise ValueError("an average needs at least one row to average (INS-R17)")
    total = sum(one.amount.minor_units for one in evidence)
    count = len(evidence)
    rounded = (abs(total) + count // 2) // count
    return Figure(
        amount=Money.from_minor(-rounded if total < 0 else rounded), from_evidence=tuple(evidence)
    )


def the_excess_of(*, spent: Figure, usual: Figure) -> Figure:
    """`INS-R17`, `INS-R04`: how far above a baseline a month has gone, as a member reads it.

    Spending is negative in the value itself (`SPD-R03`), so "above its usual" is "more spent
    than usual": the excess is the usual figure less the month's, which is the money the month
    has gone past its baseline by, and it is positive because it is what a member would not
    have spent.
    """
    return Figure(
        amount=usual.amount - spent.amount,
        from_evidence=(*spent.from_evidence, *usual.from_evidence),
    )


#: `INS-R03`: a piece of a sentence — words, one of the finding's own rows, or a figure from them.
Piece = str | Evidence | Figure


@dataclass(frozen=True)
class Sentence:
    """`INS-R03`: a one-sentence explanation, built from the rows it rests on.

    It holds pieces rather than a finished string, so the engine can ask which rows a sentence
    names and which figures it prints before it raises anything: a sentence that cites a row
    its finding does not carry is refused rather than stored.
    """

    pieces: tuple[Piece, ...]

    def reads_as(self) -> str:
        """`INS-R01`: the sentence as a member reads it — its words, its rows and its figures."""
        return "".join(piece if isinstance(piece, str) else piece.reads_as for piece in self.pieces)

    def figures(self) -> tuple[Money, ...]:
        """`INS-R03`: every figure the sentence prints, in the order it prints them."""
        return tuple(piece.amount for piece in self.pieces if isinstance(piece, Figure))

    def rests_on(self) -> tuple[Evidence, ...]:
        """`INS-R03`: every row the sentence names, whether by itself or through a figure."""
        rows: list[Evidence] = []
        for piece in self.pieces:
            if isinstance(piece, Evidence):
                rows.append(piece)
            elif isinstance(piece, Figure):
                rows.extend(piece.from_evidence)
        return tuple(rows)


def the_sentence(*pieces: Piece) -> Sentence:
    """`INS-R03`: a sentence from its pieces, which is the only way one is made."""
    return Sentence(pieces=pieces)


class EstimatePeriod(StrEnum):
    """`INS-R04`, `INS-R18`: what an estimate is for — a month's rate, or a single payment."""

    MONTH = "MONTH"
    ONE_PAYMENT = "ONE_PAYMENT"

    @property
    def in_words(self) -> str:
        """`INS-R04`: how a screen names the period beside the amount."""
        return "a month" if self is EstimatePeriod.MONTH else "once"


@dataclass(frozen=True)
class Estimate:
    """`INS-R04`: what a finding is worth, as an estimate rather than money already saved.

    The amount is a saving, so it is positive and a whole number of minor units, and
    `in_words` is how a screen labels it: `SPD-R23` forbids presenting it as money a member
    has already saved. The period travels with it, because `INS-R29`'s total is a month's and
    `INS-R18`'s second payment is not a rate a month at all.
    """

    amount: Money
    period: EstimatePeriod = EstimatePeriod.MONTH

    @property
    def in_words(self) -> str:
        """`INS-R04`, `SPD-R23`: the amount, the period it is for, and the word "about".

        The word is what marks it an estimate: `SPD-R23` forbids presenting the figure as money a
        member has already saved, and "about" says so in three letters where "an estimate" needed
        ten and ran a card's row onto a second line (`INS-R33`).
        """
        return f"about {self.amount.format()} {self.period.in_words}"


@dataclass(frozen=True)
class Finding:
    """`INS-R01`, `INS-R06`: what one rule found, before the engine has decided anything about
    it.

    A rule answers with these and nothing else, so what the engine compares — the key, the
    rows, the sentence — is on the record rather than in whatever the rule happened to do
    besides. A rule with nothing above its threshold answers with no finding at all
    (`INS-R06`), and a finding with no evidence, or one whose sentence names a row outside its
    evidence, is refused by the engine (`INS-R02`, `INS-R03`).
    """

    rule: RuleName
    severity: Severity
    confidence: Confidence
    confidence_measure: str
    explanation: Sentence
    evidence: tuple[Evidence, ...]
    dedup_key: str
    estimate: Estimate | None = None


@dataclass(frozen=True)
class Insight:
    """`INS-R01`, `INS-R11`, `INS-R12`: one finding as the household keeps it.

    `explanation` is the sentence rendered (`INS-R01` asks for a sentence rather than pieces),
    and `evidence_fingerprint` is how the row answers `INS-R11`'s question the next time the
    rules run: the same key and the same fingerprint is the same finding and leaves the row
    alone. An insight whose evidence has gone keeps its id, its key and its raised time and
    gains `withdrawn_at` (`INS-R12`), which is what "recorded rather than silently deleted"
    means for a row.
    """

    id: str
    household_id: str
    rule: RuleName
    severity: Severity
    confidence: Confidence
    confidence_measure: str
    explanation: str
    evidence: tuple[Evidence, ...]
    estimate: Estimate | None
    dedup_key: str
    evidence_fingerprint: str
    raised_at: datetime
    updated_at: datetime
    withdrawn_at: datetime | None = None

    @property
    def is_open(self) -> bool:
        """`INS-R12`: an insight that has not been withdrawn is one a member may read."""
        return self.withdrawn_at is None

    @property
    def is_withdrawn(self) -> bool:
        """`INS-R12`: its finding stopped being true, and the row was kept rather than deleted."""
        return self.withdrawn_at is not None


def the_dedup_key(*, rule: RuleName, identifies: Sequence[str]) -> str:
    """`INS-R01`, `SPD-R19`: the stable identity of a finding, whatever order its parts arrive
    in.

    Two computations that reach the same finding build the same key, because the key is the
    rule's own name and the sorted names of what it found and nothing else — which is what
    "one insight with one deduplication key, however often the rules run" comes to.
    """
    return ":".join([rule.value, "+".join(sorted(identifies))])


def the_evidence_fingerprint(evidence: Sequence[Evidence]) -> str:
    """`INS-R11`, `INS-R23`: whether the rows behind a finding have changed since it was raised.

    The rows are taken in a settled order, so a rule that hands the same rows over in another
    order has not changed the finding's evidence and does not move it.
    """
    return " ".join(sorted(one.fingerprint for one in evidence))


#: `INS-R03`, `LLM-R12`: the shape one rendered amount has — `Money.format`'s symbol, its digits,
#: its thousands separators and its two decimals. The symbol is what tells an amount from every
#: other number a sentence prints: a date, a count in words or a per cent carries none.
AN_AMOUNT_IN_A_SENTENCE = re.compile(r"\$[0-9][0-9,]*\.[0-9]{2}")


def the_amounts_a_sentence_prints(sentence: str) -> tuple[Money, ...]:
    """`INS-R03`, `LLM-R12`: every money amount a rendered sentence prints, in the order it does.

    A sentence renders its rows and its figures through `Money.format` (`SPD-R08`), so the amounts
    it names are exactly the text that rendering leaves — which is how a narration's payload can
    carry the figures of an insight without the sentence's words, and the words are what `LLM-R13`
    forbids (a bill's name and two rules' subjects are merchants).

    **They are magnitudes, and that is the sentence's own reading.** `reads_as` prints a figure as
    what was spent, never as a minus (`INS-R03`), so a price rise's two amounts come back as `15.99`
    and `18.00`. A narration that names either of them is naming a figure the insight's own sentence
    names, which is what `LLM-R19`'s check compares against.
    """
    return tuple(
        Money.parse(found.group(0)) for found in AN_AMOUNT_IN_A_SENTENCE.finditer(sentence)
    )

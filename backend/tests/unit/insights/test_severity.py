"""A severity as a person reads it: `INS-R31`'s words, beside the colour it may not rely on.

`SPD-R34` is the rule this spec's scenario is a case of: nothing is carried by a colour alone. The
words are this layer's, because a screen that invented them would be inventing the vocabulary
`INS-R01` names, and the glyph and the card's edge beside them are the approved sheet's own — the
same division `BIL-R31` settled for a bill's state.
"""

from __future__ import annotations

from spendle.insights.domain.insight import Severity


def test_INS_R31_every_severity_reads_as_a_word_of_its_own() -> None:
    """`INS-R31`, `SPD-R34`: three severities, three words, none blank and no two alike.

    What a screen prints for a severity is this layer's answer rather than the enum's own name, and
    no two severities share one. The pair that matters most is `ALERT` and `WARNING`: the approved
    sheet gives them the one alert colour and tells them apart by a glyph and an edge, so a member
    with that colour thrown away still has to be able to tell them apart — which is this test's
    second assertion, and `INS-S34`'s "the rows differ without relying on color".
    """
    said = {severity: severity.in_words for severity in Severity}

    assert said == {
        Severity.INFO: "Info",
        Severity.WARNING: "Warning",
        Severity.ALERT: "Alert",
    }
    assert all(words.strip() for words in said.values()), said
    assert len(set(said.values())) == len(Severity), said

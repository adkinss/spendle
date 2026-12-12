"""What a response tells a client about a tag: `TAG-R01`, `TAG-R04`, `TAG-R08`.

The conventions are the parent spec's, and the same ones `spendle.categories.api.facts` follows:
every instant is written in UTC (`SPD-R05`), and what a screen *does* with a value belongs to the
screen.

Two shapes are worth saying out loud. A tag's colour crosses as the token's own name (`chart-3`)
rather than as a hex value, because `TAG-R03` draws it from the project's chart palette and a client
that received `#f472b6` would have to know which token that is to draw the other seven beside it.
And a scope crosses as **both** the id and the name: the id is what a request sends back when it
makes a tag or changes a transaction's category, and the name is what a member reads, because
`TAG-R04` draws a tag as its name and its colour together and a scope is drawn as *Everywhere* or
*Dining*.
"""

from __future__ import annotations

from pydantic import BaseModel

from spendle.tags.application.ports import TagWithUsage


class TagFacts(BaseModel):
    """`TAG-R01`, `TAG-R04`: one tag, with the facts a screen draws it by."""

    id: str
    name: str
    color: str
    category_id: str | None
    category_name: str | None
    created_at: str


class TagRowFacts(TagFacts):
    """`TAG-R08`: the same tag with how many transactions carry it, which the set answers with.

    The count is on the set's rows rather than in a read of its own, because that is the read a
    delete is confirmed from: the approved `settings-tags.html` draws a *Transactions* column beside
    each tag, and the number a member presses Delete beside is the number the act removes.
    """

    transactions: int


class TagsFacts(BaseModel):
    """`TAG-R06`: the set every member reads, in the household's own order."""

    tags: list[TagRowFacts]


class MadeTagFacts(BaseModel):
    """The tag a create, a rename or a recolour leaves behind (`TAG-R01`)."""

    tag: TagFacts


def tag_facts(one: TagWithUsage) -> TagFacts:
    """`TAG-R01`: one tag as a client is told about it."""
    return TagFacts(
        id=one.tag.id,
        name=one.tag.name,
        color=one.tag.color.value,
        category_id=one.tag.category_id,
        category_name=one.category_name,
        created_at=one.tag.created_at.isoformat(),
    )


def tag_row_facts(one: TagWithUsage) -> TagRowFacts:
    """`TAG-R08`: one tag of the set, with the count a delete is confirmed from."""
    return TagRowFacts(**tag_facts(one).model_dump(), transactions=one.usage.transactions)

"""The restore's rules: `OPS-R23` and `OPS-R24`, as checks about a dump and a database.

Three questions, and each is answered with a sentence or with nothing at all:

- **May this dump be written anywhere?** (`the_refusal_for_a_dump`, `OPS-R23`.) Its bytes have to be
  the bytes its manifest is the SHA-256 of, and the revision the manifest names has to be one this
  version of spendle knows how to reach: the migration step that runs afterwards (`OPS-R25`) walks
  the chain this image ships, so a revision from a *later* spendle is one nothing here can arrive
  at, and a database written from such a dump would be at a schema nothing here could read.
- **May it be written *here*?** (`the_refusal_for_a_database_that_holds`, `OPS-R24`.) A database
  that already holds data is refused unless the operator said `--replace`, and the sentence names
  both counts, because those two numbers are what the decision is made on.
- **What does a database hold?** (`WhatADatabaseHolds` and `the_count_of`.) The two counts `OPS-R24`
  names and `OPS-R25` reports, and the phrase for one of them, so the refusal and the report read as
  the same words.
- **What does a database hold?** (`WhatADatabaseHolds` and `the_count_of`.) The two counts `OPS-R24`
  names and `OPS-R25` reports, and the phrase for one of them, so the refusal and the report read as
  the same words.

None of this reads a database, a file or the clock: a dump's bytes, a manifest and a set of known
revisions are values, and the two counts are numbers somebody else read.
"""

from __future__ import annotations

from dataclasses import dataclass

from spendle.operations.domain.backups import TheManifest, the_checksum_of


@dataclass(frozen=True)
class WhatADatabaseHolds:
    """`OPS-R24`: how much data a database holds, which is what a restore decides on."""

    members: int
    transactions: int

    @property
    def holds_nothing(self) -> bool:
        """Whether this database holds nothing, which is the ordinary case for a restore."""
        return self.members == 0 and self.transactions == 0


def the_refusal_for_a_dump(
    *, dump: bytes, manifest: TheManifest, known_revisions: frozenset[str]
) -> str | None:
    """`OPS-R23`: what is wrong with this dump, or nothing when it may be written.

    Two checks, in the order they are worth doing: the bytes first, because a file whose checksum
    disagrees with its manifest is not the dump the manifest was written for at all, and then the
    revision, which is a question about *this image* rather than about the file. Both name what was
    compared, because an operator comparing two digests by hand is exactly what this sentence is
    for, and neither writes anything: the caller has not touched the database yet.
    """
    checksum = the_checksum_of(dump)
    if checksum != manifest.sha256:
        return (
            f"the dump does not match its manifest: it is {checksum} and the manifest names"
            f" {manifest.sha256}, so the file has changed since the backup was taken"
        )
    if manifest.schema_revision not in known_revisions:
        return (
            f"the dump is at schema revision {manifest.schema_revision}, which this version of"
            " spendle does not know: restore it with the spendle version that took it"
        )
    return None


def the_refusal_for_a_database_that_holds(held: WhatADatabaseHolds) -> str | None:
    """`OPS-R24`: the sentence when this database already holds data, and nothing when it does not.

    A database holding nothing is not refused: restoring into one is the ordinary case, and an
    operator who is rebuilding an instance should not have to say `--replace` to do it. When it
    holds something, the two counts are the sentence's substance — "this database already holds
    data" would send an operator to count by hand — and the flag's name is the sentence's last word,
    because `OPS-R24`'s refusal is also the instruction.
    """
    if held.holds_nothing:
        return None
    return (
        f"the database already holds {the_count_of(held.members, 'member')} and"
        f" {the_count_of(held.transactions, 'transaction')}: say --replace to write over them"
    )


def the_count_of(count: int, what: str) -> str:
    """One count and what it counts, as the refusal above and the report of `OPS-R25` write it.

    Shared rather than written twice so the number an operator refused on and the number they read
    afterwards are the same words; `what` is a singular noun, and the plural is its own `s` because
    every noun this is called with has one.
    """
    return f"{count} {what}" if count == 1 else f"{count} {what}s"

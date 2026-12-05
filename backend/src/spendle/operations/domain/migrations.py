"""What the application expects of the schema, and the sentence when it is not that (`OPS-R06`).

`OPS-R06` has two halves, and this file is the second: the application "SHALL refuse to start when
the database's schema revision is not the one it expects". What it expects is the head of the
migration chain in the image; what the database is at is the revision Alembic recorded when the
migration step last ran. So the rule is a comparison of two strings and the sentence built from
them, which is why it is here and not in an adapter: no database is needed to read it, and the two
callers — a start that refuses (`entrypoints/starting`) and a readiness check that fails
(`adapters/schema`) — want the same words about the same two revisions.
"""

from __future__ import annotations


def the_refusal_for(applied: str | None, expected: str) -> str | None:
    """`OPS-R06`: the sentence naming both revisions when they differ, and nothing when they match.

    Nothing is the ordinary answer, and it is what lets a process go on: the start serves, and
    readiness confirms the schema. When the two differ the sentence names what the database is at
    and what this version expects, because an operator who has to choose between running the
    migration step and putting the previous image back needs exactly those two facts.

    `applied` is `None` rather than an exception when the revision could not be read: a start and a
    readiness check both ask a database that may be gone, and neither may die on that
    (`OPS-R11`). A database the migrations have never touched records nothing at all, which is a
    sentence of its own rather than an empty string in the other one.
    """
    if applied == expected:
        return None
    if applied is None:
        return (
            f"the database records no schema revision, and this version expects {expected}:"
            " run the migration step"
        )
    return (
        f"the database is at revision {applied}, and this version expects {expected}:"
        " run the migration step"
    )

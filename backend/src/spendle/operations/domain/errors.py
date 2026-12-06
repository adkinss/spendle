"""The refusals the operations area raises on purpose: `OPS-R17`, `OPS-R22`.

Nothing here is answered to a browser. These are the facts an operator meets — a dump that could not
be taken, a destination that will not take a backup, a revision that cannot be read — and the two
surfaces that meet them are the command line, which prints the sentence and exits non-zero, and the
worker, whose record of a job's failure is `OPS-R15`'s row. That is why `OPS-R22` says a backup that
cannot be written is "recorded as a failure": the record is the job's, and the words are these.
"""

from __future__ import annotations

from spendle.shared.domain.errors import SpendleError


class TheDumpCouldNotBeTaken(SpendleError):
    """`OPS-R17`: `pg_dump` refused, or could not be run at all.

    What the tool said is the sentence, because that is what says why: a password that is not the
    one the role has, a server that is not up, a database that is not there. Nothing has been
    written when this is raised — the dump is taken before anything lands — so a failure here leaves
    the directory exactly as it was (`OPS-R22`).
    """

    code = "dump_not_taken"


class TheBackupCouldNotBeWritten(SpendleError):
    """`OPS-R22`: the destination would not take the backup.

    The sentence names the directory and what the operating system said, because that is what an
    operator goes and looks at. Whether a file landed part-way is answered rather than guessed: the
    manifest is written last, so a dump with no manifest is not a backup, and retention neither
    counts it nor deletes an older one because of it.
    """

    code = "backup_not_written"


class TheRevisionCouldNotBeRead(SpendleError):
    """`OPS-R17`: the schema revision could not be read, so a manifest cannot name one.

    The refusals the readiness check makes about the same query are a report rather than an error —
    a part that failed (`OPS-R11`) — but a manifest has nowhere to report to: it has to name a
    revision, so a backup whose revision is unreadable is a backup that is not taken.
    """

    code = "revision_unreadable"


class TheBackupCannotBeRead(SpendleError):
    """`OPS-R23`: what an operator pointed the restore at is not one backup's two files.

    The sentence names the path, or the manifest that should have been beside it, because the path
    is what they typed. A backup is a pair (`OPS-R17`) and its manifest is looked for beside the
    dump, so a path that is not a dump is refused as such: reading a manifest as though it were a
    dump would fail the checksum check afterwards with a sentence about a file nobody chose.
    """

    code = "backup_unreadable"


class TheRestoreWasRefused(SpendleError):
    """`OPS-R23`, `OPS-R24`: the restore did not run, and nothing was written.

    The sentence is the rule's own (`domain/restoring.py`), because the three checks answer three
    different things an operator acts on — a dump that is not its manifest's, a revision from
    another version of spendle, and a database that already holds data. What this refusal adds is
    that it came before the database was touched.
    """

    code = "restore_refused"


class TheDumpCouldNotBeLoaded(SpendleError):
    """`OPS-R25`: `psql` refused the dump, or could not be run at all.

    What the tool said is the sentence, because that is what says why: a statement the dump holds
    and the schema does not allow, a server that is not up, a database that is not there. Nothing
    has been written when this is raised — the emptying of the schema and the dump are one
    transaction (D27) — so a failure here leaves the database exactly as it was, which is also what
    `OPS-R23` promises about the checks.
    """

    code = "dump_not_loaded"


class TheExportIsIncomplete(SpendleError):
    """`OPS-R27`: the files handed to an export are not the ones an export holds.

    This is a programming error rather than a member's: four areas each answer the files they own,
    and an area that answered nine of ten — or a file nobody asked for — is a bug in that area, not
    something a member can act on. It is raised rather than answered because a ZIP that is quietly
    missing a file is a file a member would have to notice by hand, and the sentence names the file
    that is wrong so the log says which area to look at.

    A Member's export and an Owner's are two different sets (`OPS-R29`), so the expectation is
    decided by the role asking: what is a gap for one is a leak for the other.
    """

    code = "export_incomplete"


class TheExportWouldHoldACredential(SpendleError):
    """`OPS-R29`, `OPS-R30`: a file's columns include one a person could sign in with.

    The rule is the operations area's and the file is not: `OPS-R30` says an export SHALL NOT hold a
    credential or a token hash, and it says so about *every* file, including the member list that
    `OPS-R29` gives an Owner. So the check is made here, once, over every file of every export,
    rather than left to four areas to remember — and it refuses before the archive is written, so
    nothing leaves the instance with a hash in it.

    The column is named in the sentence, because the answer to this is a column list somewhere.
    """

    code = "export_would_hold_a_credential"

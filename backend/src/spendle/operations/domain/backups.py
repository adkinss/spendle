"""The backup and the retention pass: `OPS-R17`, `OPS-R19`, `OPS-R22`, as rules about files.

Four rules, and none of them reads a database or the system clock:

- **What a backup's manifest names** (`TheManifest`, `OPS-R17`): the spendle version, the schema
  revision, the time the dump was taken and a SHA-256 of it. It is written *after* the dump, so the
  manifest is the marker that says a backup finished — which is how `OPS-R22`'s "as if it had
  succeeded" becomes a fact about files rather than a rule somebody has to remember.
- **How a backup is named** (`the_name_of_a_backup`): the instant it was taken at, in UTC, to the
  microsecond. So a directory listing reads as a history, and two backups taken at different
  instants cannot share a name and quietly replace each other.
- **Which of them go** (`the_ones_to_delete`, `OPS-R19`): the newest fourteen are kept and the older
  ones are deleted. The newest is never among the deleted *by construction* rather than by a check:
  it is the first of the list ordered newest-first, and the answer is that list read from the
  fourteenth position onwards.
- **The address a tool is given** (`the_address_a_tool_is_given`, `OPS-R37`): `pg_dump` and
  `pg_restore` speak libpq, so the asyncpg driver is stripped; and the password is answered apart
  from the address, because an argument is readable by every process on the machine.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from urllib.parse import urlsplit, urlunsplit

#: `OPS-R19`: how many backups are kept. Fourteen daily backups, and the fifteenth is what starts
#: deleting — one a day is what the worker takes (`OPS-R18`), so this is a fortnight.
KEEPING = 14
#: The two files a backup is, after the name `the_name_of_a_backup` builds.
DUMP_SUFFIX = ".dump"
MANIFEST_SUFFIX = ".manifest.json"
#: The shape of a name: the instant, to the microsecond, in UTC (`-` where a filesystem would rather
#: not see `:`).
_THE_INSTANT_AS_A_NAME = "%Y-%m-%dT%H-%M-%S.%fZ"


@dataclass(frozen=True)
class TheManifest:
    """`OPS-R17`: the four facts a backup names, written beside its dump as JSON.

    The field is named after the algorithm rather than called "checksum", so a reader of the file
    knows what the value is without guessing, and a restore checks it before writing anything
    (`OPS-R23`).
    """

    spendle_version: str
    schema_revision: str
    taken_at: datetime
    sha256: str

    def as_json(self) -> str:
        """The manifest as its file holds it: those four facts, sorted, and nothing else."""
        return (
            json.dumps(
                {
                    "spendle_version": self.spendle_version,
                    "schema_revision": self.schema_revision,
                    "taken_at": self.taken_at.isoformat(),
                    "sha256": self.sha256,
                },
                indent=2,
                sort_keys=True,
            )
            + "\n"
        )

    @classmethod
    def from_json(cls, text: str) -> TheManifest:
        """The manifest a file holds, or a `ValueError` where the file is not one.

        A manifest that cannot be read is not a backup's, and the answer to one is to treat its pair
        as something that is not a backup rather than to invent a time for it (`OPS-R22`).
        """
        held = json.loads(text)
        return cls(
            spendle_version=str(held["spendle_version"]),
            schema_revision=str(held["schema_revision"]),
            taken_at=datetime.fromisoformat(str(held["taken_at"])),
            sha256=str(held["sha256"]),
        )


@dataclass(frozen=True)
class Backup:
    """One backup on disk: the name its two files share, and the manifest it holds."""

    name: str
    manifest: TheManifest


def the_checksum_of(dump: bytes) -> str:
    """`OPS-R17`: the dump's SHA-256 as hex, which a restore checks first (`OPS-R23`)."""
    return hashlib.sha256(dump).hexdigest()


def the_name_of_a_backup(taken_at: datetime) -> str:
    """`OPS-R17`: the instant a backup was taken at, as the name its two files share.

    In UTC and to the microsecond, so names sort the way instants do and two backups taken within
    the same second are two backups rather than one.
    """
    return f"spendle-{taken_at.astimezone(UTC).strftime(_THE_INSTANT_AS_A_NAME)}"


def the_ones_to_delete(backups: Sequence[Backup], *, keeping: int = KEEPING) -> tuple[Backup, ...]:
    """`OPS-R19`: the backups older than the newest `keeping` of them, newest first.

    Read from position `keeping` of the list ordered newest-first, so the newest — the first of that
    list — cannot be in the answer however many backups there are. Fourteen backups or fewer means
    this answers nothing at all, which is what "keep the last 14" has to mean.
    """
    newest_first = sorted(backups, key=_newest_first, reverse=True)
    return tuple(newest_first[keeping:])


def the_address_a_tool_is_given(url: str) -> tuple[str, str | None]:
    """`OPS-R37`: the address a command-line tool is given, and its password apart from it.

    The application's own address names the asyncpg driver, which libpq does not know, and carries a
    password in it. Both come off: the driver because `pg_dump` would refuse the address outright,
    and the password because an argument is readable by every process on the machine through `ps`,
    and a log line quoting the command would be a credential in the log. The caller puts the
    password in the child process's environment, where only the same user can read it.
    """
    parts = urlsplit(url)
    host = parts.hostname or ""
    if parts.port is not None:
        host = f"{host}:{parts.port}"
    if parts.username:
        host = f"{parts.username}@{host}"
    address = urlunsplit((parts.scheme.partition("+")[0], host, parts.path, "", ""))
    return address, parts.password


def _newest_first(backup: Backup) -> tuple[datetime, str]:
    """The order the retention pass reads backups in: by the instant, then by name for a tie."""
    return (backup.manifest.taken_at, backup.name)

"""`psql`: how a dump is replayed into a database (`OPS-R25`, D27).

A subprocess and nothing more, as `dumping.py` is for `pg_dump`, and for the same reasons: the tool
is the pinned client of the image, the address is libpq's with the password kept out of the argument
list (`OPS-R37`), and the argument list is built by a function so *what would be run* can be held to
without running it.

**The schema is emptied first, and the dump follows it in one transaction.** A plain dump
(`OPS-R17`) carries no `DROP` of its own — the command that takes it is given neither `--clean` nor
`--if-exists` — so replaying it over a schema that already has its tables fails on the first
`CREATE TABLE`. The two statements below are what make the database one that a dump fits into, and
they cover a database the migrations have never touched as well, where there is no schema at all.
Both go to `psql` in *one* transaction (`--single-transaction`), so a dump that fails half way
leaves the database exactly as it was rather than as an empty schema — the promise `OPS-R23` makes
writing nothing until the checks pass, kept by the tool rather than by a rule.

**The dump is text, so the tool is `psql`** (D27): `pg_restore` reads the custom and tar formats and
refuses a text one. `psql` comes from the same pinned `postgresql-client-16` the image installs for
`pg_dump`, so a restore needs no second package and no second image.
"""

from __future__ import annotations

import asyncio
import os

from spendle.operations.domain.backups import the_address_a_tool_is_given
from spendle.operations.domain.errors import TheDumpCouldNotBeLoaded

#: The tool (`D27`): from the image, rather than a path a setting could point somewhere else.
PSQL = "psql"
#: How long a load may take before it is stopped, which is the patience a dump is given too.
TIMEOUT_SECONDS = 600.0
#: `OPS-R25`: what a dump is replayed into. The cascade is what takes the tables a dump does not
#: hold — one a later revision added — with it, and the `CREATE` is needed because a plain dump does
#: not make its own schema (`--no-owner --no-acl`, `OPS-R17`): the two statements are the pair that
#: leaves `public` exactly as empty as the dump expects to find it.
_EMPTY_THE_SCHEMA = "DROP SCHEMA public CASCADE;\nCREATE SCHEMA public;\n"


def the_command_for(url: str) -> tuple[tuple[str, ...], dict[str, str]]:
    """`OPS-R25`, `OPS-R37`: the argument list and the environment `psql` is given.

    The address is libpq's and the password is separate from it (`the_address_a_tool_is_given`).
    `--single-transaction` is what makes the emptying and the dump one transaction, `ON_ERROR_STOP`
    is what makes the first statement the tool refuses end the load rather than be stepped over —
    without it `psql` would report every later error and answer success — and `--no-password` keeps
    the tool from waiting for input no container could give it.
    """
    address, password = the_address_a_tool_is_given(url)
    command = (
        PSQL,
        "--no-password",
        "--single-transaction",
        "--set=ON_ERROR_STOP=on",
        "--quiet",
        f"--dbname={address}",
    )
    return command, ({} if password is None else {"PGPASSWORD": password})


def the_input_for(dump: bytes) -> bytes:
    """`OPS-R25`: the schema emptied and then the dump — what `psql` is given on its input.

    A value rather than a call inside the loader, so *what would be replayed* can be held to without
    running it: the tests of `OPS-R25` assert that the emptying comes first and the dump follows,
    and that is only checkable if the whole input is one thing.
    """
    return _EMPTY_THE_SCHEMA.encode("utf-8") + dump


class Psql:
    """`OPS-R25`: the database, as the tool that replays a dump into it."""

    def __init__(self, url: str, *, timeout: float = TIMEOUT_SECONDS) -> None:
        """The owner's address, which is whose rights the load runs with (`OPS-R06`)."""
        self._url = url
        self._timeout = timeout

    async def loaded(self, dump: bytes) -> None:
        """The dump, replayed into the database at this address.

        The child inherits this process's environment and is given the password in it, which is the
        one variable `psql` reads a credential from. A tool that cannot be run at all — it is not in
        the image, say — is the same kind of failure and the same refusal.
        """
        command, environment = the_command_for(self._url)
        try:
            running = await asyncio.create_subprocess_exec(
                *command,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env={**os.environ, **environment},
            )
        except OSError as refusal:
            raise TheDumpCouldNotBeLoaded(f"{PSQL} could not be run: {refusal}") from refusal

        try:
            async with asyncio.timeout(self._timeout):
                _out, err = await running.communicate(the_input_for(dump))
        except TimeoutError as refusal:
            running.kill()
            raise TheDumpCouldNotBeLoaded(
                f"{PSQL} did not finish within {self._timeout:.0f} seconds"
            ) from refusal

        if running.returncode != 0:
            said = err.decode("utf-8", "replace").strip()
            raise TheDumpCouldNotBeLoaded(f"{PSQL} refused with {running.returncode}: {said}")

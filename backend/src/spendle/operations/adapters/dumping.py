"""`pg_dump`: how a backup's dump is taken (`OPS-R17`, D20, **D25**).

A subprocess and nothing more. The tool is the PostgreSQL client the backend image installs at the
server's own major version (D20), and the argument list is built by `the_command_for` — a function
rather than a method, so *what would be run* can be held to without running it: the tests of
`OPS-R17` assert that no password is in it (`OPS-R37`), which is only checkable if the list is a
value.

**Plain SQL, no owner and no grants.** `OPS-R17` asks for a dump an operator could restore by hand,
and the restore of `OPS-R25` runs the migration step afterwards — which is what makes the roles and
grants again. So the dump is text (`--format=plain`), it sets no owner (`--no-owner`) and it carries
no grants (`--no-acl`). Being text is also what lets the tests of `OPS-S16` read a dump and look for
a credential in it.

**The password goes in the child's environment.** `PGPASSWORD` beside `--no-password`: the tool
never stops to ask a question no container could answer, and no credential is in a command line that
every process on the machine can read through `ps`.
"""

from __future__ import annotations

import asyncio
import os

from spendle.operations.domain.backups import the_address_a_tool_is_given
from spendle.operations.domain.errors import TheDumpCouldNotBeTaken

#: The tool (`D20`): from the image, rather than a path a setting could point somewhere else.
PG_DUMP = "pg_dump"
#: How long a dump may take before it is stopped. A household's database is megabytes, and a tool
#: that has not finished in ten minutes is not going to.
TIMEOUT_SECONDS = 600.0


def the_command_for(url: str) -> tuple[tuple[str, ...], dict[str, str]]:
    """`OPS-R17`, `OPS-R37`: the argument list and the environment `pg_dump` is given.

    The address is libpq's and the password is separate from it (`the_address_a_tool_is_given`); the
    switches are the ones this module's docstring explains, and `--no-password` is the one that
    keeps the tool from waiting for input.
    """
    address, password = the_address_a_tool_is_given(url)
    command = (
        PG_DUMP,
        "--format=plain",
        "--no-owner",
        "--no-acl",
        "--no-password",
        f"--dbname={address}",
    )
    return command, ({} if password is None else {"PGPASSWORD": password})


class PgDump:
    """`OPS-R17`: the database at this address, as a dump."""

    def __init__(self, url: str, *, timeout: float = TIMEOUT_SECONDS) -> None:
        self._url = url
        self._timeout = timeout

    async def taken(self) -> bytes:
        """The dump, or a refusal carrying what the tool itself said.

        The child inherits this process's environment and is given the password in it, which is the
        one variable `pg_dump` reads a credential from. A tool that cannot be run at all — it is not
        in the image, say — is the same kind of failure and the same refusal.
        """
        command, environment = the_command_for(self._url)
        try:
            running = await asyncio.create_subprocess_exec(
                *command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env={**os.environ, **environment},
            )
        except OSError as refusal:
            raise TheDumpCouldNotBeTaken(f"{PG_DUMP} could not be run: {refusal}") from refusal

        try:
            async with asyncio.timeout(self._timeout):
                out, err = await running.communicate()
        except TimeoutError as refusal:
            running.kill()
            raise TheDumpCouldNotBeTaken(
                f"{PG_DUMP} did not finish within {self._timeout:.0f} seconds"
            ) from refusal

        if running.returncode != 0:
            said = err.decode("utf-8", "replace").strip()
            raise TheDumpCouldNotBeTaken(f"{PG_DUMP} refused with {running.returncode}: {said}")
        return out

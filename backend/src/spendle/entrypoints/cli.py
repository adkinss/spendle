"""`spendle <command>`: the commands an operator runs from the container (`IDN-R32`, `OPS-R01`).

Two subcommands: `migrate` — the step `docker-compose.yml` runs before the application starts, which
makes the schema and the role the application connects as (`OPS-R06`) — and `recover`, `IDN-R32`'s
way back into a household whose Owner cannot sign in. The backup commands are 9.4's and 9.5's, and
they belong here rather than in a module of their own, because an operator meets one command line.

Neither command needs a session or a password (`IDN-R33`), so neither is a route: they read their
settings from the environment (`OPS-R02`), build an engine of their own, and print what they did. A
refusal is printed to stderr and answered with a non-zero status, so a script around it can tell.

**The two commands read different surfaces, and that is deliberate.** `recover` needs the whole of
the application's configuration, because it builds a database and signs a link; `migrate` needs two
connections and nothing else, so it reads `MigrationSettings` — which keeps the session secret and
the encryption key out of the migration container entirely.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from collections.abc import Sequence
from typing import NoReturn

from spendle.categories.adapters.starting import SqlStartingCategories
from spendle.identity.adapters.database import create_database
from spendle.identity.application.recovery import RecoveredOwner, RecoverOwner
from spendle.identity.domain.links import RESET_LIFETIME
from spendle.operations.adapters.environment import (
    MigrationSettings,
    Settings,
    read_migration_settings,
    read_settings,
)
from spendle.operations.adapters.migrating import PostgresMigrations
from spendle.operations.application.migrating import MigrationReport, RunTheMigrationStep
from spendle.operations.domain.roles import connection_of
from spendle.shared.domain.clock import Clock, SystemClock
from spendle.shared.domain.errors import InvalidSetting, SpendleError

#: `IDN-R32`: how the command exits. It has nothing to do with the API's statuses: 0 did it, 1
#: refused it, and 2 is a command line that could not be read.
DONE = 0
REFUSED = 1
REFUSED_USAGE = 2

#: `IDN-R32`: where the link it prints points, which is `APP_BASE_URL` and the page that reads it.
RESET_PATH = "/reset"
HOURS_IN_A_LINK = int(RESET_LIFETIME.total_seconds() // 3600)


class UsageRefused(Exception):
    """A command line the parser could not read, kept so `main` can answer with a status."""


class Parser(argparse.ArgumentParser):
    """A parser that refuses a command line by raising, rather than by exiting under its caller.

    `argparse` prints its message and calls `sys.exit(2)`, which is right for a script and wrong for
    the one function the tests drive. The message is printed here and the status is answered by
    `main`, the way `entrypoints/api.main` answers a setting it cannot use (`OPS-R02`).
    """

    def error(self, message: str) -> NoReturn:
        """Print the refusal and the usage, and raise it rather than exit."""
        self.print_usage(sys.stderr)
        print(f"{self.prog}: {message}", file=sys.stderr)
        raise UsageRefused(message)


def main(argv: Sequence[str] | None = None, *, clock: Clock | None = None) -> int:
    """Run one command, and answer with the status a shell branches on.

    The clock is a parameter for the reason `entrypoints/api.build` takes one: it is the seam that
    pins "now" (`FCT-R03`), so a test drives a recovery at an instant of its own choosing.

    Each command reads the settings it needs, and the refusal of a bad one is answered here rather
    than by the command: a script around `spendle migrate` sees the same sentence and the same
    non-zero status whether the command line or a setting was wrong.
    """
    parser = parser_for()
    try:
        arguments = parser.parse_args(list(sys.argv[1:] if argv is None else argv))
        if arguments.command is None:
            parser.error("a command is required: spendle migrate, or spendle recover <login name>")
    except UsageRefused:
        return REFUSED_USAGE

    try:
        if arguments.command == "migrate":
            return _migrate(read_migration_settings(os.environ), clock=clock or SystemClock())
        settings = read_settings(os.environ)
        return _recover(settings, arguments.login_name, clock=clock or SystemClock())
    except InvalidSetting as refusal:
        return _refused(str(refusal))


def parser_for() -> Parser:
    """The command line as an operator reads it, and the usage `spendle --help` shows."""
    parser = Parser(prog="spendle", description="Spendle's commands.")
    commands = parser.add_subparsers(dest="command", metavar="<command>")
    commands.add_parser(
        "migrate",
        help="bring the database to the schema the application expects",
        description=(
            "Run the migrations as the owner role, and make sure the role `DATABASE_URL` names"
            " exists with the rights the application uses. It runs before the application starts"
            " and may be run again: a migration already applied changes nothing."
        ),
    )
    recover = commands.add_parser(
        "recover",
        help="print a fresh one-hour reset link for a named active Owner",
        description=(
            "Print a fresh reset link for a named ACTIVE Owner. It needs no session and no"
            " password, so it works when nobody can sign in; other login names are refused."
        ),
    )
    recover.add_argument("login_name", metavar="login name", help="the Owner's login name")
    return parser


def _migrate(settings: MigrationSettings, *, clock: Clock) -> int:
    """`OPS-R06`: the schema and the application's role, or the one sentence that says why not.

    The clock is the same seam as everywhere else (`FCT-R03`), and here it is what the step records
    the time a migration was applied by (`OPS-R07`): the process hands in nothing and gets the
    system clock, and a test hands in a fixed one.
    """
    owner = connection_of(settings.database_owner_url, setting="DATABASE_OWNER_URL")
    application = connection_of(settings.database_url, setting="DATABASE_URL")
    step = RunTheMigrationStep(
        database=PostgresMigrations(owner_url=settings.database_owner_url),
        owner=owner,
        application=application,
        clock=clock,
    )
    try:
        report = asyncio.run(step())
    except SpendleError as refusal:
        return _refused(str(refusal))
    _show_migration(report)
    return DONE


def _show_migration(report: MigrationReport) -> None:
    """What the step did, in the two lines an operator needs to see.

    The revision is the first of them (`OPS-R07`): after an upgrade, "which schema is this database
    at now" is the question an operator is holding, and `migration_records` is where the answer with
    its time is kept. A household that runs everything as one role gets the sentence saying so
    rather than silence: "nothing was made" is a fact about the configuration, not a failure.
    """
    print(f"Migrated {report.database} to {report.revision}.")
    if report.role is None:
        print(
            "The application connects as the owner, so no role was made and no grants were changed."
        )
        return
    print(f"Role {report.role.name} may use the schema, and the audit trail is read-only.")
    print("The record of this revision and its time is in migration_records.")


def _recover(settings: Settings, login_name: str, *, clock: Clock) -> int:
    """`IDN-R32`: the link, or the one sentence that says why there is none."""
    return asyncio.run(_print_link(settings, login_name, clock=clock))


async def _print_link(settings: Settings, login_name: str, *, clock: Clock) -> int:
    """Recover the Owner, print what an operator copies, and dispose of the engine."""
    # The writer of `CAT-R03`'s set is handed in because the identity database asks for one;
    # recovery never starts a household, so nothing here calls it (slice 4.2's note, `api.py`).
    database = create_database(
        settings.database_url,
        starting=lambda connection: SqlStartingCategories(connection, clock=clock),
    )
    recover = RecoverOwner(
        database=database, clock=clock, secret=settings.session_secret.encode("utf-8")
    )
    try:
        made = await recover(login_name)
    except SpendleError as refusal:
        return _refused(str(refusal))
    finally:
        await database.dispose()
    _show(made, base_url=settings.app_base_url)
    return DONE


def _show(made: RecoveredOwner, *, base_url: str) -> None:
    """`IDN-R32`: the link, and the two facts that say what it is — `links.html`'s words."""
    print(f"Reset link for {made.member.login_name} ({made.member.role.value.title()})")
    print(f"{base_url}{RESET_PATH}/{made.token}")
    print(
        f"Expires in {HOURS_IN_A_LINK} hour, single use."
        " The act has been written to the audit trail."
    )


def _refused(refusal: str) -> int:
    """One sentence on stderr, and a status a script can branch on."""
    print(f"spendle: {refusal}", file=sys.stderr)
    return REFUSED


if __name__ == "__main__":
    raise SystemExit(main())

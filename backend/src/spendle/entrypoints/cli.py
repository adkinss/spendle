"""`spendle <command>`: the commands an operator runs from the container (`IDN-R32`, `OPS-R01`).

One subcommand so far — `recover`, `IDN-R32`'s way back into a household whose Owner cannot sign
in — and the dispatcher it grows into: `migrate` and the backup commands are later slices', and they
belong here rather than in a module of their own, because an operator meets one command line.

The command needs no session and no password (`IDN-R33`), so it is not a route: it reads the same
settings the API process does (`OPS-R02`), builds an engine of its own, and prints what it did. A
refusal is printed to stderr and answered with a non-zero status, so a script around it can tell.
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
from spendle.operations.adapters.environment import Settings, read_settings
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
    """
    parser = parser_for()
    try:
        arguments = parser.parse_args(list(sys.argv[1:] if argv is None else argv))
        if arguments.command is None:
            parser.error("a command is required: spendle recover <login name>")
        settings = read_settings(os.environ)
    except UsageRefused:
        return REFUSED_USAGE
    except InvalidSetting as refusal:
        return _refused(str(refusal))
    if arguments.command == "recover":
        return _recover(settings, arguments.login_name, clock=clock or SystemClock())
    # Unreachable: the parser admits the two commands above and nothing else.
    parser.error(f"no such command: {arguments.command}")


def parser_for() -> Parser:
    """The command line as an operator reads it, and the usage `spendle --help` shows."""
    parser = Parser(prog="spendle", description="Spendle's commands.")
    commands = parser.add_subparsers(dest="command", metavar="<command>")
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

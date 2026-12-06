"""The command line: `spendle recover <login-name>` (`IDN-R32`, `IDN-R33`).

The command is the answer when no Owner can sign in: it needs no session and no password, because it
is not a route at all — it reads its settings from the environment and talks to the database
directly. What this file holds is what the command does *before* it touches a database: the argument
it insists on. Its happy path, and the refusals that need the household, are lived against a real
database in `tests/integration/identity/test_recovery.py`.
"""

from __future__ import annotations

import pytest

from spendle.entrypoints import cli


def test_IDN_R32_the_command_refuses_a_recovery_with_no_login_name(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`IDN-R32`: the command names a member, so calling it without one is a usage refusal."""
    for arguments in ([], ["recover"]):
        assert cli.main(arguments) == cli.REFUSED_USAGE

    refusal = capsys.readouterr().err
    assert "login name" in refusal
    assert "recover" in refusal


def test_IDN_R32_the_command_refuses_a_recovery_that_names_two_members(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`IDN-R32`: one named Owner, so a second login name is refused rather than ignored."""
    assert cli.main(["recover", "sam", "alex"]) == cli.REFUSED_USAGE

    refusal = capsys.readouterr().err
    assert "alex" in refusal


def test_the_command_refuses_a_subcommand_it_does_not_have(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A name the command does not answer to is refused, and never silently does nothing."""
    assert cli.main(["recovers", "sam"]) == cli.REFUSED_USAGE

    refusal = capsys.readouterr().err
    assert "recovers" in refusal
    assert "recover" in refusal


def test_OPS_R25_the_command_refuses_a_restore_with_no_dump(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`OPS-R25`: a restore names the backup it is made from, so calling it without one is usage.

    The path is what decides which dump is replayed, and there is no guessing at the newest backup
    from a command line that named none: an operator who typed no path gets a usage refusal rather
    than a restore of whatever happened to be there.
    """
    assert cli.main(["restore"]) == cli.REFUSED_USAGE

    refusal = capsys.readouterr().err
    assert "restore" in refusal
    assert "dump file" in refusal

"""The layering rule of `PLAN.md` section 3, held against fixture trees and the real source tree.

A checker that reports nothing proves nothing unless it is shown to report something, so every
wrong-way import the rule names has a tree of its own here. The last test points the same checker at
`backend/src`, so an arrow that points the wrong way fails the day it is written.
"""

from __future__ import annotations

from pathlib import Path

from tests.support.environment import REPO_ROOT
from tests.support.layering import layering_violations

BACKEND_SRC = REPO_ROOT / "backend" / "src"
ANOTHER_AREA_REASON = (
    "a domain module imports spendle.accounts.domain.accounts, which belongs to another area"
)


def violation_reasons(files: dict[str, str], tmp_path: Path) -> list[str]:
    """The reasons the checker gives for a small source tree written to disk."""
    root = tmp_path / "src"
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return [line.split(": ", 1)[1] for line in layering_violations(root)]


def test_a_domain_importing_a_third_party_library_is_a_violation(tmp_path: Path) -> None:
    """`domain` holds the rules, so it may not reach for a library the rest of the app uses."""
    reasons = violation_reasons(
        {"spendle/identity/domain/credentials.py": "import sqlalchemy\n"}, tmp_path
    )
    assert reasons == ["a domain module imports sqlalchemy, which is outside the standard library"]


def test_a_domain_importing_another_area_is_a_violation(tmp_path: Path) -> None:
    """No area reaches into another area's layers, however convenient it looks."""
    reasons = violation_reasons(
        {
            "spendle/identity/domain/credentials.py": (
                "from spendle.accounts.domain.accounts import Account\n"
            )
        },
        tmp_path,
    )
    assert reasons == [ANOTHER_AREA_REASON]


def test_an_application_importing_adapters_is_a_violation(tmp_path: Path) -> None:
    """`application` uses ports, so it names no repository."""
    reasons = violation_reasons(
        {
            "spendle/identity/application/create_member.py": (
                "from spendle.identity.adapters.members import SqlMembers\n"
            )
        },
        tmp_path,
    )
    assert reasons == [
        "an application imports spendle.identity.adapters.members from the adapters layer"
    ]


def test_an_adapters_importing_the_api_is_a_violation(tmp_path: Path) -> None:
    """`api` sits above `adapters`, so an adapter importing it would close a cycle."""
    reasons = violation_reasons(
        {
            "spendle/identity/adapters/members.py": (
                "from spendle.identity.api.routes import members_router\n"
            )
        },
        tmp_path,
    )
    assert reasons == ["an adapter imports spendle.identity.api.routes from the api layer"]


def test_a_relative_import_that_points_the_wrong_way_is_a_violation(tmp_path: Path) -> None:
    """A relative import is resolved before it is judged, so dots hide nothing."""
    reasons = violation_reasons(
        {
            "spendle/identity/domain/credentials.py": (
                "from ...accounts.domain.accounts import Account\n"
            )
        },
        tmp_path,
    )
    assert reasons == [ANOTHER_AREA_REASON]


def test_an_import_under_type_checking_is_still_a_violation(tmp_path: Path) -> None:
    """An import for type checking is still a dependency, so it is still judged."""
    reasons = violation_reasons(
        {
            "spendle/identity/domain/credentials.py": (
                "from typing import TYPE_CHECKING\n\nif TYPE_CHECKING:\n    import sqlalchemy\n"
            )
        },
        tmp_path,
    )
    assert reasons == ["a domain module imports sqlalchemy, which is outside the standard library"]


def test_a_tree_that_obeys_the_rule_has_no_violations(tmp_path: Path) -> None:
    """The four arrows the rule allows, and the composition root, which is above all of them."""
    reasons = violation_reasons(
        {
            "spendle/shared/domain/errors.py": "class SpendleError(Exception):\n    pass\n",
            "spendle/identity/domain/credentials.py": (
                "import re\n\nfrom spendle.shared.domain.errors import SpendleError\n"
            ),
            "spendle/identity/application/create.py": (
                "from spendle.identity.domain.credentials import SpendleError\n"
            ),
            "spendle/identity/adapters/members.py": (
                "from spendle.identity.application.create import SpendleError\n"
            ),
            "spendle/identity/api/routes.py": (
                "from spendle.identity.application.create import SpendleError\n"
            ),
            "spendle/entrypoints/api.py": (
                "from spendle.identity.api.routes import SpendleError\n"
            ),
        },
        tmp_path,
    )
    assert reasons == []


def test_the_real_source_tree_obeys_the_layering_rule() -> None:
    """Every import in `backend/src`, walked with `ast`, points the way `PLAN.md` section 3 says."""
    assert layering_violations(BACKEND_SRC) == []

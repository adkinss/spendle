"""The claim's own rules: the token, the address it names, and who may claim (`SYN-R01`, `SYN-R02`).

These are the claim flow's rules with no route, no socket and no database in the way: what a pasted
setup token decodes to, which addresses Spendle will claim, how an address may be written down
(`SYN-R11`), and the role that may manage a connection. `SYN-S02` is here because the refusal is the
rule's; `tests/integration/sync/test_claim.py` is the same refusal as a member meets it.

Slice 3.3 adds the two `SYN-S12` rules at the bottom of this file, because they are about the same
refusals: what a refusal may quote, and that redaction is total.
"""

from __future__ import annotations

import base64
from datetime import UTC, datetime

import pytest

from spendle.shared.domain.errors import Forbidden, ValidationFailed
from spendle.shared.domain.viewer import Role, Viewer
from spendle.sync.domain.addresses import redacted
from spendle.sync.domain.connections import (
    new_connection,
    require_an_owner,
    require_room_for_another,
)
from spendle.sync.domain.errors import InvalidClaimAddress, SetupTokenUnreadable, TooManyConnections
from spendle.sync.domain.services import Service, limit_for
from spendle.sync.domain.setup_tokens import claim_address_of
from spendle.sync.domain.states import ConnectionState
from spendle.sync.domain.ways import Way
from tests.support.sync import setup_token_for

#: The address the SimpleFIN Bridge's own token decodes to, as the approved mock draws it.
THE_ADDRESS = "https://bridge.simplefin.org/claim/ec7f1d4a"
#: The instant these rule tests make a connection at.
CREATED_AT = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)


def a_viewer(*, role: Role) -> Viewer:
    """The viewer a request is resolved to, with the role a test is about."""
    return Viewer(
        household_id="household-1", member_id="member-1", role=role, time_zone="America/New_York"
    )


def test_a_base64_token_decodes_to_the_claim_address_it_names() -> None:
    """`SYN-R02`: the token the Bridge hands over is Base64 of one claim address."""
    assert claim_address_of(setup_token_for(THE_ADDRESS)) == THE_ADDRESS


def test_a_pasted_token_is_read_with_the_whitespace_a_paste_leaves() -> None:
    """A token copied from the Bridge arrives with a newline on it, and that is still the token."""
    assert claim_address_of(f"  {setup_token_for(THE_ADDRESS)}\n") == THE_ADDRESS


@pytest.mark.parametrize(
    ("token", "fragment"),
    [
        ("not-a-token!!", "not a setup token"),
        (base64.b64encode(b"\xff\xfe\x00\x01").decode("ascii"), "text"),
        (setup_token_for("   "), "empty"),
    ],
)
def test_a_token_that_cannot_be_read_is_refused(token: str, fragment: str) -> None:
    """`SYN-R02`: a token that is not Base64, is not text, or names nothing, is refused.

    The sentence says which of the three it was in the words section 6 approves, so each case checks
    that its own sentence is the one that arrived.
    """
    with pytest.raises(SetupTokenUnreadable) as refused:
        claim_address_of(token)
    assert fragment in str(refused.value)
    assert refused.value.field == "setup_token"


def test_SYN_S02_a_token_whose_address_is_not_https_is_refused() -> None:
    """`SYN-R02`: the decoded address must be `https`, and `http` is refused with the reason."""
    with pytest.raises(InvalidClaimAddress) as refused:
        claim_address_of(setup_token_for("http://bridge.example/claim/abc"))
    assert "http" in str(refused.value)
    assert "https" in str(refused.value)
    assert refused.value.field == "setup_token"


@pytest.mark.parametrize(
    "address",
    [
        "https://",
        "https://bridge.example:notaport/claim/abc",
        "bridge.example/claim/abc",
    ],
)
def test_an_address_spendle_cannot_claim_is_refused(address: str) -> None:
    """`SYN-R02`: no host, a port that is not a number and no scheme are the same refusal."""
    with pytest.raises(InvalidClaimAddress):
        claim_address_of(setup_token_for(address))


def test_SYN_R11_an_address_is_written_down_as_its_host_and_port_and_nothing_else() -> None:
    """`SYN-R11`, `SPD-R30`: a URL written anywhere is its host, with no credential and no path."""
    with_credentials = "https://bridge-user:bridge-password@bridge.simplefin.org/claim/ec7f1d4a"
    with_a_token = "https://127.0.0.1:8443/simplefin/claim/claim-token-1"
    assert redacted(with_credentials) == "bridge.simplefin.org"
    assert redacted(with_a_token) == "127.0.0.1:8443"
    for written in (redacted(with_credentials), redacted(with_a_token)):
        assert "bridge-password" not in written
        assert "ec7f1d4a" not in written
        assert "claim-token-1" not in written


def test_SYN_S12_a_refused_address_is_quoted_redacted() -> None:
    """`SYN-R11`: what a refusal quotes is redacted, so a path holding a token is not echoed back.

    A token that decodes to an address Spendle will not claim is still a token, and the address
    inside it carries whatever the Bridge put there — a password, and a one-time token in the path.
    The refusal says which host it was about, and nothing that could be used to call it.
    """
    address = "https://bridge-user:a-bridge-password@bridge.example:notaport/claim/ec7f1d4a"

    with pytest.raises(InvalidClaimAddress) as refused:
        claim_address_of(setup_token_for(address))

    message = str(refused.value)
    assert "bridge.example" in message
    assert "a-bridge-password" not in message
    assert "ec7f1d4a" not in message
    assert refused.value.address == "bridge.example"


def test_SYN_S12_redaction_is_total_so_every_url_can_be_written_down() -> None:
    """`SYN-R11`, `SPD-R30`: whatever the address is, redacting it answers rather than raising."""
    assert redacted("https://user:pass@bridge.example:notaport/x") == "bridge.example"
    assert redacted("https://") == ""
    assert redacted("not an address at all") == ""


@pytest.mark.parametrize("role", [Role.MEMBER, Role.VIEWER])
def test_SYN_R01_only_an_owner_manages_a_connection(role: Role) -> None:
    """`SYN-R01`, `IDN-R50`: a Member and a Viewer are refused, and the sentence names who may act.

    Section 6 of the plain-words amendment: the sentence says the role in words and never the code
    the API branches on, so the assertion is that the Owner is named and no `MEMBER` or `VIEWER` is
    in it.
    """
    with pytest.raises(Forbidden) as refused:
        require_an_owner(a_viewer(role=role))
    assert refused.value.role is role
    assert "Only an Owner" in str(refused.value)
    assert role.value not in str(refused.value)


def test_SYN_R01_an_owner_may_manage_a_connection() -> None:
    """`SYN-R01`: the rule lets an Owner through, which is what makes it a rule and not a wall."""
    require_an_owner(a_viewer(role=Role.OWNER))


def test_SYN_R06_a_household_holds_five_simplefin_connections_and_the_sixth_is_refused() -> None:
    """`SYN-R06`: the number is the service's, and the refusal names the service and the number.

    The limit is a limit per service (`SYN-R53`'s list), so what is held here is `SIMPLEFIN`'s own
    number and not a household's: the room one service's connections fill is not the room of
    another's, which is what the restated rule changed. The list holds one service in this version,
    so the number is asserted against the one the rule names — five — and the assertion that the
    refusal carries the service's own word is what makes the sentence a screen can act on.
    """
    assert limit_for(Service.SIMPLEFIN) == 5, "`SYN-R06`: the SimpleFIN number is five"
    require_room_for_another(0, service=Service.SIMPLEFIN)
    require_room_for_another(limit_for(Service.SIMPLEFIN) - 1, service=Service.SIMPLEFIN)
    for held in (limit_for(Service.SIMPLEFIN), limit_for(Service.SIMPLEFIN) + 1):
        with pytest.raises(TooManyConnections) as refused:
            require_room_for_another(held, service=Service.SIMPLEFIN)
        assert refused.value.service is Service.SIMPLEFIN
        assert refused.value.limit == 5
        assert "SimpleFIN" in str(refused.value), "the refusal does not name the service"
        assert "5" in str(refused.value), "the refusal does not name the number"


def test_SYN_R07_a_new_connection_is_active_and_its_name_is_trimmed() -> None:
    """`SYN-R07`, `SYN-R08`, `SYN-R53`, `SYN-R58`: a name, a service, a way, a state, its times.

    A connection is made `ACTIVE`, which is what a successful claim leaves (`SYN-S06`); the state a
    failed validation leaves is `SYN-R32`'s and `SYN-R33`'s and is written by the act that made the
    call, not by this builder. The service and the way arrive with it (`SYN-R53`, `SYN-R58`): each
    is set when the connection is made and is never changed afterwards, so the builder that makes
    one is where both are given, and neither has a default that could fill in the wrong one.
    """
    made = new_connection(
        id="connection-1",
        household_id="household-1",
        name="  Northfield Bank  ",
        service=Service.SIMPLEFIN,
        way=Way.SYNC,
        created_by_member_id="member-1",
        now=CREATED_AT,
    )
    assert made.name == "Northfield Bank"
    assert made.service is Service.SIMPLEFIN
    assert made.way is Way.SYNC
    assert made.state is ConnectionState.ACTIVE
    assert made.created_by_member_id == "member-1"
    assert made.created_at == CREATED_AT
    assert made.last_successful_sync_at is None
    assert made.last_attempt_at is None
    assert made.is_live is True
    # The credential is not part of the record at all (`SYN-R09`, `SYN-R11`).
    assert "access_url" not in {field for field in vars(made)}


@pytest.mark.parametrize("bad", ["", "   ", "\t", "a" * 65])
def test_SYN_R07_a_connection_needs_a_name(bad: str) -> None:
    """`SYN-R07`: a blank name and one longer than a name may be are the same refusal."""
    with pytest.raises(ValidationFailed):
        new_connection(
            id="connection-1",
            household_id="household-1",
            name=bad,
            service=Service.SIMPLEFIN,
            way=Way.SYNC,
            created_by_member_id="member-1",
            now=CREATED_AT,
        )

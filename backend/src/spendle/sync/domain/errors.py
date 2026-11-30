"""The refusals of the connection area, each with a code a client can branch on.

Every one is a `SpendleError` from `shared/domain`, so the API layer translates them in one place
and a rule never becomes an accidental 500 (`SPD-R27`).

Slice 3.1 adds the five the client of the bank raises. Two of them are the address rule (`SYN-R03`):
an address that is loopback, link-local, private or otherwise not public, and a name that resolves
to nothing at all — both refusals of what was pasted rather than failures of the call, and both
raised before a packet is sent. Three are what can happen on the wire: a bank that does not answer
(`SYN-R42`), a bank that answers a status this client does not accept, and an answer whose body is
not the Account Set it should be (`SYN-R43`). The two refusals `SYN-R02` and `SYN-R04` name — a
token that is not Base64, an address that is not `https`, a claim answered `403` — arrive with the
claim flow in slice 3.2, which is where a token is first read.
"""

from __future__ import annotations

from spendle.shared.domain.errors import SpendleError, ValidationFailed


class AddressNotPublic(ValidationFailed):
    """`SYN-R03`: an address that is not one Spendle will call, refused before any request.

    The sentence names the host, the address it resolved to and the kind of address that is, because
    the thing to fix is in the household's network or on the token, not on the form the token was
    pasted into.
    """

    code = "address_not_public"
    field = "setup_token"

    def __init__(self, *, host: str, address: str, problem: str) -> None:
        if host == address:
            sentence = (
                f"Spendle calls only public addresses, and {address} is {problem}, so no request"
                " was made."
            )
        else:
            sentence = (
                f"Spendle calls only public addresses, and {host!r} resolves to {address}, which is"
                f" {problem}, so no request was made."
            )
        super().__init__(sentence)
        self.host = host
        self.address = address
        self.problem = problem


class AddressNotResolvable(ValidationFailed):
    """`SYN-R03`: a claim address whose host resolves to nothing.

    A refusal rather than a failure, for the same reason the rule above is one: a host that does not
    exist is something the member pasted, and the form can say so.
    """

    code = "address_not_resolvable"
    field = "setup_token"

    def __init__(self, host: str) -> None:
        super().__init__(f"There is no address {host!r} resolves to, so no request was made.")
        self.host = host


class ProviderUnreachable(SpendleError):
    """`SYN-R42`: the bank did not answer — a transport failure, or a `5xx`.

    One refusal for both, because `SYN-R42` treats them as one thing: the retry of a run is the same
    three tries with the same increasing waits, and after the last of them the connection is
    `NEEDS_ATTENTION` with this sentence recorded.
    """

    code = "provider_unreachable"

    def __init__(self, problem: str) -> None:
        super().__init__(f"The bank did not answer: {problem}.")
        self.problem = problem


class ProviderRefused(SpendleError):
    """A status this client does not accept, reported rather than guessed at.

    Slice 3.2 gives the claim's `403` its own refusal and the states of `SYN-R32` and `SYN-R33` get
    theirs in slice 3.5; what is here is the answer to every other status, so a `400` or a `404`
    from a claim address is a refusal a member can read instead of a body read as an Access URL.
    """

    code = "provider_refused"

    def __init__(self, status: int) -> None:
        super().__init__(f"The bank answered {status}, which is not an answer Spendle accepts.")
        self.status = status


class ProviderAnswerUnreadable(SpendleError):
    """`SYN-R43`: a body that cannot be parsed, or one that is not an Account Set.

    Not a retry: `SYN-R42` retries a transport failure and a `5xx`, and an answer that arrived and
    cannot be read is the source's own problem, recorded as a failure of the run.
    """

    code = "provider_answer_unreadable"

    def __init__(self, problem: str) -> None:
        super().__init__(f"The bank's answer could not be read: {problem}.")
        self.problem = problem

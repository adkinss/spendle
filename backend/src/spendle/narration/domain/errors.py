"""The refusals of the narration area, each with a code a client can branch on.

Every one is a `SpendleError` from `shared/domain`, so the API layer translates them in one place
and a rule never becomes an accidental 500 (`SPD-R27`). The three here are what a call can come to:
a provider that does not answer within the deadline, one that answers a status this client does not
accept, and one whose body cannot be read as a chat completion (`LLM-R27`'s malformed answer). All
three are `ExternalFailure`s, so the API layer answers them as a `502` and the page around the
summary keeps working — the last clause of `LLM-R09`, proven where the page is (slice 10.6).

A discarded narration is deliberately **not** here. It is not a failure of the call but a judgement
about a reply that arrived, made by the amount check of `LLM-R19`, and it belongs to slice 10.4.
"""

from __future__ import annotations

from spendle.shared.domain.errors import ExternalFailure


class ProviderUnreachable(ExternalFailure):
    """`LLM-R09`: the provider did not answer within the deadline, or answered a `5xx`.

    One refusal for both, because `LLM-R09` treats them as one thing: the call is retried once and
    then given up on, and what a member is shown afterwards is "summary unavailable" rather than
    which of the two it was. It is the only refusal of this area that is retried, because it is the
    only one where asking again could have a different answer.
    """

    code = "narration_provider_unreachable"

    def __init__(self, problem: str) -> None:
        super().__init__(f"The model provider did not answer: {problem}.")
        self.problem = problem


class ProviderRefused(ExternalFailure):
    """`LLM-R09`, `LLM-R27`: a status this client does not accept — a refusal, or a wrong key.

    Not retried, and deliberately: the same request with the same key would be refused again, so the
    single retry `LLM-R09` allows is kept for the failures that could answer differently.
    """

    code = "narration_provider_refused"

    def __init__(self, status: int) -> None:
        super().__init__(
            f"The model provider answered {status}, which is not an answer Spendle accepts."
        )
        self.status = status


class ProviderAnswerUnreadable(ExternalFailure):
    """`LLM-R27`: a body that cannot be read as a chat completion, or one that holds no choice.

    A body that arrived and cannot be read is the provider's own problem rather than this
    household's, and it is not retried for the same reason a refusal is not. An answer with no
    `choices` in it is refused here rather than read as a narration of no text, which is the rule
    `SYN-R43` already makes for an Account Set with no accounts: "nothing to say" and "not an
    answer" are two different answers.
    """

    code = "narration_provider_answer_unreadable"

    def __init__(self, problem: str) -> None:
        super().__init__(f"The model provider's answer could not be read: {problem}.")
        self.problem = problem

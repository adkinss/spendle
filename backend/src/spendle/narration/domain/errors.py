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

from datetime import datetime

from spendle.shared.domain.errors import Conflict, ExternalFailure, NotFound, ValidationFailed
from spendle.shared.domain.timezone import Zone, as_moment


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


class BaseUrlNotAllowed(ValidationFailed):
    """`LLM-R03`, `LLM-R07`: a base URL that is not one Spendle will call.

    Two rules reach this refusal, and the sentence says which: the shape of an endpoint address —
    `http` or `https`, a host, no credentials in it, no query — and the scheme rule, which accepts a
    plain `http` address only when it is on the household's own network. It is a validation failure
    rather than a conflict, because the thing to fix is what was typed, and it is raised before
    anything is stored or sent.
    """

    code = "base_url_not_allowed"
    field = "base_url"


class BaseUrlNotResolvable(ValidationFailed):
    """`LLM-R07`: a base URL whose host resolves to nothing, refused before anything is sent.

    A refusal rather than a failure for the reason `SYN-R03`'s is one: a host that does not exist is
    something the Owner typed, and the form can say so rather than the request failing.
    """

    code = "base_url_not_resolvable"
    field = "base_url"

    def __init__(self, host: str) -> None:
        super().__init__(f"There is no address {host!r} resolves to, so no request was made.")
        self.host = host


class PayloadPreviewNotConfirmed(Conflict):
    """`LLM-R04`, `D34`: AI summaries are turned on by confirming what was shown.

    The switch on the settings screen is not the way in: an Owner turns them on by looking at the
    exact request that would be sent and confirming *that*, so a request that turns them on without
    carrying the preview's own fingerprint is refused with nothing written. It is a conflict rather
    than a validation failure, because nothing about the request is wrong: the step that has to come
    first has not happened. Section 5.14 of the plain-words amendment names the two states *See what
    would be sent first.* and *If your figures change, the new body is shown before anything is
    turned on.*, which is what the two sentences below say; *payload* is section 6's word to drop.

    **The second refusal is the figures having moved.** `D34` has the server build the request again
    when it is turned on, so an Owner who confirmed one whose figures have since changed is refused
    with *that* said rather than with "see it first" — the preview was seen, and what is needed is
    to see the new one, which is why the two are one refusal with two sentences.
    """

    code = "payload_preview_not_confirmed"
    field = "enabled"

    def __init__(self, *, the_body_has_moved: bool = False) -> None:
        if the_body_has_moved:
            sentence = (
                "Your figures have changed since that preview, so the request that would be sent"
                " is not the one you confirmed: look at the new one and confirm it."
            )
        else:
            sentence = (
                "See what would be sent first. Nothing is turned on until you confirm the exact"
                " request that would go out."
            )
        super().__init__(sentence)
        self.the_body_has_moved = the_body_has_moved


class NarrationIsOff(Conflict):
    """`LLM-R01`: AI summaries are off for this household, so nothing is sent.

    One refusal for the two ways a household has nothing to call with — the switch is off, or no
    address and model have been saved — because `LLM-R06` reaches a provider *through* both and the
    schema already refuses a switch that is on with nothing to call. What a member is told is the
    same either way: AI summaries are off and an Owner turns them on in Settings → AI summaries.
    Section 5.14 of the plain-words amendment has the screen say *AI summaries are off* and names
    that menu item, so the sentence says the same. It is a conflict rather than a validation
    failure, because nothing about the request is wrong: the feature is not on.
    """

    code = "narration_is_off"

    def __init__(self) -> None:
        super().__init__(
            "AI summaries are off, so no summary was made and nothing was sent."
            " An Owner turns them on in Settings → AI summaries."
        )


class NoNarrationYet(NotFound):
    """`LLM-R17`, `LLM-R22`: this member has not been given a narration yet, so there is none.

    A narration is asked for rather than pushed (`LLM-R17`), so a member who has never asked has
    none — which is what the card's "ask for a summary" control is for. It is an absence rather than
    a refusal of the request, so it is `NotFound`, as every other absence in this application is.
    """

    code = "no_narration_yet"

    def __init__(self) -> None:
        super().__init__(
            "This member has not been given a summary yet: ask for one, and it is made from the"
            " figures this member may read."
        )


class DailyLimitReached(Conflict):
    """`LLM-R10`, `LLM-S03`: the household has made its summaries for today.

    The sentence names the moment the limit resets in the household's own clock, and the instant
    travels beside it so a screen can render it itself (`SPD-R05`) rather than reading a time out of
    the prose. It is a conflict rather than a validation failure, because nothing about the request
    is wrong: the household's own day refuses it, and an Owner can raise the limit.
    """

    code = "daily_limit_reached"

    def __init__(self, *, limit: int, resets_at: datetime, zone: Zone) -> None:
        super().__init__(
            f"This household has made its {limit} summaries for today. The limit resets at"
            f" midnight — {as_moment(resets_at, zone)} — and an Owner can raise it in"
            " Settings → AI summaries."
        )
        self.limit = limit
        self.resets_at = resets_at

    def details(self) -> dict[str, object]:
        """`LLM-S03`: the moment the limit resets, as an instant a client renders itself."""
        return {"resets_at": self.resets_at.isoformat()}

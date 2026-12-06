"""The narration settings as a response carries them (`LLM-R05`, `LLM-R08`), and the payload preview
(`LLM-R14`).

One model per route, and the settings one deliberately has no field for the API key. `LLM-R05` says
no route returns it after it is saved, and a response shape that has no field for it is what makes
that true of every route rather than of the routes somebody remembered. What a response says about
the key is `api_key_saved` — a boolean named for what it is, so a client cannot read a flag as a
value.

**The preview's model carries the body as text** (`LLM-R14`, `D34`): a client draws the exact body
that would be sent, and the fingerprint it sends back with the switch is the digest of that text.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from spendle.narration.application.preview import ThePayloadPreview
from spendle.narration.domain.settings import NarrationSettings


class NarrationSettingsFacts(BaseModel):
    """`LLM-R03`, `LLM-R05`: the switch, the four settings, and never the key."""

    model_config = ConfigDict(extra="forbid")

    #: `LLM-R01`: off in every new install, and on only once an Owner has confirmed the preview
    #: (`LLM-R04`).
    enabled: bool
    base_url: str
    model: str
    daily_limit: int
    #: `LLM-R05`: whether a key is stored. The key itself is never in a response, and this is the
    #: whole of what a screen is told about it.
    api_key_saved: bool


def settings_facts(settings: NarrationSettings) -> NarrationSettingsFacts:
    """One settings record, as the response body."""
    return NarrationSettingsFacts(
        enabled=settings.enabled,
        base_url=settings.base_url,
        model=settings.model,
        daily_limit=settings.daily_limit,
        api_key_saved=settings.api_key_saved,
    )


class PayloadPreviewFacts(BaseModel):
    """`LLM-R14`, `LLM-R16`, `D34`: the body that would be sent, and what turning it on needs.

    `payload` is the body as text, because that is what a call sends and what the fingerprint is a
    digest of: a client draws it as it stands and sends `fingerprint` back with the switch, so what
    an Owner confirms is the exact body rather than a rendering of it.
    """

    model_config = ConfigDict(extra="forbid")

    #: `LLM-R15`: the day the figures were read at, where the member asking is.
    as_of: str
    #: `LLM-R12`: the month the figures are about.
    month: str
    #: `LLM-R16`: the requirements text sent to the provider beside the body.
    instruction: str
    #: `LLM-R12`, `LLM-R14`: the exact JSON body.
    payload: str
    #: `D34`: the body's SHA-256, which the enable request has to carry back.
    fingerprint: str


def preview_facts(preview: ThePayloadPreview) -> PayloadPreviewFacts:
    """One preview, as the response body."""
    return PayloadPreviewFacts(
        as_of=preview.as_of.isoformat(),
        month=str(preview.month),
        instruction=preview.instruction,
        payload=preview.payload,
        fingerprint=preview.fingerprint,
    )

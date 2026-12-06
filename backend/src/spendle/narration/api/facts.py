"""The narration settings as a response carries them (`LLM-R05`, `LLM-R08`).

One model, and the one fact it deliberately does not have: the API key. `LLM-R05` says no route
returns it after it is saved, and a response shape that has no field for it is what makes that true
of every route rather than of the routes somebody remembered. What a response says about the key is
`api_key_saved` — a boolean named for what it is, so a client cannot read a flag as a value.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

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

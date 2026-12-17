"""The feed of one account, for the page that names it: `SYN-R62`, `SYN-R63`.

One read under `/api/accounts/{account_id}`, answered by this area because the connections are its
rows. The viewer is resolved before anything is read (`IDN-R48`), and the use case refuses an
account the member may not read with the refusal of an account that is not there (`ACC-R11`).
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

from spendle.sync.api.viewer import RequestViewer
from spendle.sync.application.feed import ConnectionNamed, ReadTheFeedOfAnAccount

#: `SYN-R63`: what feeds one account.
ACCOUNT_FEED_PATH = "/api/accounts/{account_id}/feed"


class ConnectionNamedFacts(BaseModel):
    """`SYN-R63`: a connection's id, its name and its service, and nothing else about it."""

    connection_id: str
    connection_name: str
    service: str


class FeedFacts(BaseModel):
    """`SYN-R63`: exactly the six facts the account's page reads."""

    connection_id: str
    connection_name: str
    service: str
    switch_over_date: str | None
    switched_from: ConnectionNamedFacts | None
    skipped_before_the_switch: int


def _named(one: ConnectionNamed) -> ConnectionNamedFacts:
    return ConnectionNamedFacts(
        connection_id=one.connection_id, connection_name=one.connection_name, service=one.service
    )


def account_feed_router(
    *, viewer_for: RequestViewer, read_the_feed: ReadTheFeedOfAnAccount
) -> APIRouter:
    """The router of the one read."""
    router = APIRouter()

    @router.get(ACCOUNT_FEED_PATH, response_model=None)
    async def the_feed_of_an_account(request: Request, account_id: str) -> Response:
        """`SYN-S65`, `SYN-R63`: the connection that feeds the account, or `{"feed": null}`."""
        viewer = await viewer_for(request)
        feed = await read_the_feed(viewer=viewer, account_id=account_id)
        if feed is None:
            return JSONResponse({"feed": None})
        facts = FeedFacts(
            connection_id=feed.connection.connection_id,
            connection_name=feed.connection.connection_name,
            service=feed.connection.service,
            switch_over_date=(
                None if feed.switch_over_date is None else feed.switch_over_date.isoformat()
            ),
            switched_from=None if feed.switched_from is None else _named(feed.switched_from),
            skipped_before_the_switch=feed.skipped_before_the_switch,
        )
        return JSONResponse({"feed": facts.model_dump()})

    return router

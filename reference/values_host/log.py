"""The service's log: JSON lines on standard output, one for each turn and one at start-up for
each package.

A turn's line has the time it began, the visitor's stored form for that day, how long it took,
what it was charged and, for each pane, its kind and package, how it ended, the token counts
the provider reported, the same requests' input by the host's count, their cost and the number
of tool calls, and, for a pane a fault in the host stopped, the fault's type and place. The
counts and the cost are those of the requests that were answered: what the turn was charged
also keeps the reservation of each request that reported nothing. A turn that runs past
midnight UTC is charged in full, though what its requests cost before midnight is in no total
once the day before's totals are deleted. How a pane ended is a word, not the reason it showed,
because a provider's refusal can repeat what was sent. A package's line has its declared
servers, with their addresses, and its declared models.

Nothing a visitor typed, nothing a model or a tool answered, and no network address is
written here. The libraries that carry what a model or a tool sends log requests, messages and
errors that can hold either, so they log nothing."""

from __future__ import annotations

import json
import logging
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from decimal import Decimal
from typing import TextIO

from values_host.collection import DeclaredServer, Listing
from values_host.ledger import cost
from values_host.pane import CHARACTERS_PER_TOKEN, Pane
from values_host.settings import Settings
from values_host.turn import Outcome

# The HTTP libraries, the MCP SDK, whose client logs under the name `client`, and the streaming
# library the SDK brings with it, which logs every event it sends.
LIBRARIES = ("httpx2", "httpcore2", "mcp", "client", "sse_starlette")

REPLY = "reply"
UNFINISHED = "unfinished"


def quiet_libraries() -> None:
    """Stops every record of the libraries that carry what a model or a tool sends."""
    for name in LIBRARIES:
        logging.getLogger(name).setLevel(logging.CRITICAL + 1)


class Log:
    def __init__(self, stream: TextIO) -> None:
        self._stream = stream

    def startup(self, listings: Iterable[Listing]) -> None:
        """One line for each package that can be activated: its declared servers, with their
        addresses, and its declared models."""
        for listing in listings:
            package = listing.package
            if package is not None:
                self._write(
                    {
                        "event": "package",
                        "time": _time(datetime.now(UTC)),
                        "package": package.name,
                        "servers": [_server(server) for server in package.servers],
                        "models": [model.address for model in package.models],
                    }
                )

    def turn(
        self,
        *,
        started: datetime,
        visitor: str,
        duration: float,
        charged: Decimal,
        panes: list[Pane],
        outcomes: Mapping[int, Outcome],
        settings: Settings,
    ) -> None:
        """The turn's line. A pane with no outcome did not finish: the turn was cut short."""
        self._write(
            {
                "event": "turn",
                "time": _time(started),
                "visitor": visitor,
                "duration": round(duration, 3),
                "charged": _money(charged),
                "panes": [_pane(pane, outcomes.get(index), settings) for index, pane in enumerate(panes)],
            }
        )

    def _write(self, record: dict) -> None:
        self._stream.write(json.dumps(record, ensure_ascii=False) + "\n")
        self._stream.flush()


def _pane(pane: Pane, outcome: Outcome | None, settings: Settings) -> dict:
    usage = () if outcome is None else outcome.usage
    counted = () if outcome is None else outcome.counted
    if outcome is None:
        ended = UNFINISHED
    elif outcome.reply is not None:
        ended = REPLY
    else:
        ended = outcome.cause
    return {
        "kind": pane.kind.value,
        "package": None if pane.package is None else pane.package.name,
        "fell_back": pane.failed_to_load is not None,
        "outcome": ended,
        "answered": len(usage),
        "input": sum(used.input for used in usage),
        "counted_input": sum(counted) / CHARACTERS_PER_TOKEN,
        "cached_input": sum(used.cached_input for used in usage),
        "output": sum(used.output for used in usage),
        "cost": _money(sum((cost(used, settings) for used in usage), Decimal(0))),
        "tool_calls": 0 if outcome is None else len(outcome.tool_uses),
        "fault": None if outcome is None else outcome.fault,
    }


def _server(server: DeclaredServer) -> dict:
    if server.remote:
        return {"name": server.name, "type": server.type, "url": server.url}
    return {"name": server.name, "local": True}


def _time(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat(timespec="seconds")


def _money(amount: Decimal) -> str:
    """Dollars, exactly, never in exponent form."""
    return format(amount, "f")

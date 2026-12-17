"""The limits on use, kept in memory for the one instance, and the admission of a turn.

A visitor here is a network address. What is kept in memory knows a visitor only by a digest
of the address with the process's own key, made at start and never stored, so it holds across
midnight UTC. A turn holds its visitor's address while it runs, and each of its requests is
charged to the visitor's total for the day the request is made in (see `ledger`). A
conversation is the one its cookie names. The limits:

- a message is at most the set number of characters;
- one visitor has one turn in progress at a time;
- the service holds at most the set number of conversations, and fewer for one visitor;
- the service has at most the set number of model requests in progress at once. A turn holds
  one place for each of its panes from its start to its end, and starts only if there is a
  place for every pane;
- a conversation idle for the set number of minutes is dropped;
- with live chat switched off, no turn starts.

A turn is also refused when the visitor's or the service's spending for the day has reached
its limit: when what is left of the limit is less than the least any request reserves. Once a
turn has started, each model request is reserved before it is sent, and one that would pass a
limit stops its pane with the same message."""

from __future__ import annotations

import contextlib
import math
import secrets
import time
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from values_host import turn
from values_host.ledger import SERVICE, Clock, Ledger, OverLimit, digest, least, most, utc_now
from values_host.log import Log
from values_host.pane import Pane
from values_host.provider import Provider, Usage
from values_host.settings import Settings
from values_host.turn import Outcome, Settle


class Refusal(Exception):
    """A turn or a conversation the limits do not allow. Its text says why, for the visitor."""


class LiveChatOff(Refusal):
    """Live chat is switched off."""


class TooLong(Refusal):
    """The message is longer than a message may be."""


class TurnInProgress(Refusal):
    """The visitor has a turn in progress."""


class VisitorAllowance(Refusal):
    """The visitor's spending for the day has reached its limit."""


class ServiceAllowance(Refusal):
    """The service's spending for the day has reached its limit."""


class Busy(Refusal):
    """There is not a place for a model request for every pane of the turn."""


class Full(Refusal):
    """The service, or the visitor, has as many conversations as it may."""


OFF = "Live chat is switched off at the moment, so no message can be sent."
IN_PROGRESS = "A message from your network address is still being answered. Send the next one when it is done."
BUSY = "The service is busy. Please try again shortly."
FULL = "The service is full. Please try again in a few minutes."


@dataclass
class _Conversation:
    visitor: str
    value: object
    active: datetime


class Limits:
    """The limits for the one instance. `on_drop` is given each conversation that is dropped or
    closed, so that whatever it holds open can be closed."""

    def __init__(
        self, settings: Settings, ledger: Ledger, log: Log, *, on_drop: Callable[[object], None], clock: Clock = utc_now
    ) -> None:
        self.settings = settings
        self.ledger = ledger
        self.log = log
        self._on_drop = on_drop
        self._clock = clock
        self._key = secrets.token_bytes(32)
        self._conversations: dict[str, _Conversation] = {}
        self._turns: set[str] = set()
        self._places = 0

    @property
    def conversations(self) -> int:
        return len(self._conversations)

    @property
    def places(self) -> int:
        """The places for model requests that turns hold now."""
        return self._places

    def open(self, address: str, value: object, *, replacing: str | None = None) -> str:
        """Keeps `value` as a new conversation of the visitor at `address`, and returns the
        conversation's identifier, or raises Full. The conversation `replacing` names, if any, is
        not counted, and is closed only once the new one is kept: refused, the visitor keeps it."""
        self.sweep()
        visitor = self._visitor(address)
        others = [conversation for identifier, conversation in self._conversations.items() if identifier != replacing]
        theirs = sum(1 for conversation in others if conversation.visitor == visitor)
        if len(others) >= self.settings.conversations or theirs >= self.settings.conversations_per_visitor:
            raise Full(FULL)
        if replacing is not None:
            self.close(replacing)
        identifier = secrets.token_urlsafe(32)
        self._conversations[identifier] = _Conversation(visitor, value, self._clock())
        return identifier

    def get(self, identifier: str) -> object | None:
        """The conversation, which is now active, or None when there is none: it was dropped as
        idle, closed, or never kept."""
        self.sweep()
        conversation = self._conversations.get(identifier)
        if conversation is None:
            return None
        conversation.active = self._clock()
        return conversation.value

    def close(self, identifier: str) -> None:
        conversation = self._conversations.pop(identifier, None)
        if conversation is not None:
            self._on_drop(conversation.value)

    def close_all(self) -> None:
        """Closes every conversation, as the service stops."""
        for identifier in list(self._conversations):
            self.close(identifier)

    def sweep(self) -> None:
        """Drops every conversation idle for the set number of minutes."""
        now = self._clock()
        idle = timedelta(minutes=self.settings.idle_minutes)
        for identifier, conversation in list(self._conversations.items()):
            if now - conversation.active >= idle:
                del self._conversations[identifier]
                self._on_drop(conversation.value)

    def admit(self, address: str, text: str, panes: int) -> Admission:
        """Admits a turn of `panes` panes with the message `text` from the visitor at `address`,
        or raises the Refusal that says why not."""
        settings = self.settings
        if not settings.live_chat:
            raise LiveChatOff(OFF)
        if len(text) > settings.message_limit:
            raise TooLong(f"A message may be at most {settings.message_limit:,} characters. This one has {len(text):,}.")
        visitor = self._visitor(address)
        if visitor in self._turns:
            raise TurnInProgress(IN_PROGRESS)
        try:
            self.ledger.check(address, least(settings))
        except OverLimit as over:
            raise self.allowance(over.which) from None
        if self._places + panes > settings.model_requests:
            raise Busy(BUSY)
        # The stored form for the turn's log line is taken now, so that nothing the turn's end
        # does can fail after the turn and hide why it ended.
        stored = self.ledger.visitor(address)
        self._turns.add(visitor)
        self._places += panes
        return Admission(self, address, visitor, panes, stored)

    def allowance(self, which: str) -> Refusal:
        """The refusal for a spending limit that has been reached, saying when it starts again."""
        until = _until_midnight(self._clock())
        if which == SERVICE:
            return ServiceAllowance(
                f"The service has used its allowance for today. It starts again at midnight UTC, {until}."
            )
        return VisitorAllowance(
            f"You have used today's allowance on this service. It starts again at midnight UTC, {until}. "
            "Everyone who shares your network address shares one allowance."
        )

    def _visitor(self, address: str) -> str:
        """The visitor as what is kept in memory knows them."""
        return digest(self._key, address)

    def _release(self, visitor: str, places: int) -> None:
        self._turns.discard(visitor)
        self._places -= places


class Admission:
    """An admitted turn. It holds its visitor's turn and its places until it is released, which
    `run` does when the turn ends."""

    def __init__(self, limits: Limits, address: str, visitor: str, places: int, stored: str) -> None:
        # What the turn's requests have added to the totals so far.
        self.charged = Decimal(0)
        self._limits = limits
        self._address = address
        self._visitor = visitor
        self._places = places
        # The visitor's stored form for the day the turn began, for its log line.
        self._stored = stored
        self._released = False

    def gate(self, pane: Pane) -> Settle:
        """The spending gate the turn asks before each model request: it reserves the most the
        request could cost, or stops the pane with the message for the limit."""
        limits = self._limits
        try:
            reservation = limits.ledger.reserve(self._address, most(pane, limits.settings))
        except OverLimit as over:
            raise turn.Refused(str(limits.allowance(over.which))) from None

        def settle(usage: Usage | None) -> None:
            self.charged += limits.ledger.settle(reservation, usage)

        return settle

    async def run(self, panes: list[Pane], text: str, *, provider: Provider) -> AsyncIterator[Outcome]:
        """Runs the turn, yielding each pane's outcome as it is complete. When it ends, however it
        ends, the turn is released and its line is logged, once every pane's request is over:
        the turn is closed first, which ends the panes still working, so no request is left in
        progress without a place and every request's charge is in the line."""
        limits = self._limits
        started = datetime.now(UTC)
        began = time.monotonic()
        outcomes: dict[int, Outcome] = {}
        running = turn.run(panes, text, provider=provider, settings=limits.settings, gate=self.gate)
        try:
            async with contextlib.aclosing(running):
                async for outcome in running:
                    outcomes[outcome.index] = outcome
                    yield outcome
        finally:
            self.release()
            limits.log.turn(
                started=started,
                visitor=self._stored,
                duration=time.monotonic() - began,
                charged=self.charged,
                panes=panes,
                outcomes=outcomes,
                settings=limits.settings,
            )

    def release(self) -> None:
        """Gives back the visitor's turn and the places. A second release does nothing."""
        if not self._released:
            self._released = True
            self._limits._release(self._visitor, self._places)


def _until_midnight(now: datetime) -> str:
    """How long until the next midnight UTC, in hours and minutes, rounded up to a minute."""
    now = now.astimezone(UTC)
    midnight = datetime.combine(now.date() + timedelta(days=1), datetime.min.time(), UTC)
    minutes = math.ceil((midnight - now).total_seconds() / 60)
    hours, minutes = divmod(minutes, 60)
    parts = [f"{count} {unit}{'' if count == 1 else 's'}" for count, unit in ((hours, "hour"), (minutes, "minute")) if count]
    return "in " + " and ".join(parts)

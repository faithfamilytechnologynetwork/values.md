"""The day's totals: what each visitor and the whole service have spent, and the calls made to
each tool server. They are kept in SQLite in the data directory, so a restart keeps them.

A day is a calendar day in UTC. Each day has a random key of its own, and a visitor's network
address is kept only in its stored form: a keyed digest of the address with that key. At the
first use of the ledger after midnight UTC, the previous day's key, totals and counts are
deleted, and SQLite overwrites what it deletes, so the stored form of an address changes and no
day is linked to another.

Before each model request the most it could cost is reserved against both totals: its size by
the host's count at the input price, and the limit on a reply at the output price. A
reservation that would take either total past its limit is refused. When the provider reports
what the request used, its cost replaces the reservation. When it reports nothing, the
reservation stays. The host counts four characters to a token and the provider can count more,
so a reported cost can be more than its reservation, and a total can then pass its limit by
that much. No further request is reserved against it.

A visitor is given to the ledger by their address, and each reservation is made against the
stored form of the address for the day it is made in.

One connection does all the reading and writing, under one lock, and each reservation,
correction or count is one transaction, so a restart never leaves half of one."""

from __future__ import annotations

import contextlib
import hashlib
import hmac
import ipaddress
import secrets
import sqlite3
import threading
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal

from values_host.pane import CHARACTERS_PER_TOKEN, Pane
from values_host.provider import Usage
from values_host.settings import Settings

FILE = "ledger.sqlite3"

# Prices are per million tokens.
MILLION = Decimal(1_000_000)

VISITOR = "visitor"
SERVICE = "service"

Clock = Callable[[], datetime]

_SCHEMA = """
CREATE TABLE IF NOT EXISTS day (day TEXT PRIMARY KEY, key BLOB NOT NULL, service TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS visitor (
    day TEXT NOT NULL, visitor TEXT NOT NULL, total TEXT NOT NULL, PRIMARY KEY (day, visitor)
);
CREATE TABLE IF NOT EXISTS tool (
    day TEXT NOT NULL, server TEXT NOT NULL, calls INTEGER NOT NULL, PRIMARY KEY (day, server)
);
"""


def utc_now() -> datetime:
    """The clock the day and the idle limit are read from. Tests give their own."""
    return datetime.now(UTC)


def cost(usage: Usage, settings: Settings) -> Decimal:
    """What a request cost, from what the provider reported. The cached input is part of the
    input, so it is charged once, at its own price, and the rest of the input at the input
    price."""
    return (
        (usage.input - usage.cached_input) * settings.input_price
        + usage.cached_input * settings.cached_input_price
        + usage.output * settings.output_price
    ) / MILLION


def most(pane: Pane, settings: Settings) -> Decimal:
    """The most the pane's next request could cost: its size by the host's count at the input
    price, and the limit on a reply at the output price."""
    tokens = Decimal(pane.size()) / CHARACTERS_PER_TOKEN
    return (tokens * settings.input_price + pane.reply_limit * settings.output_price) / MILLION


def least(settings: Settings) -> Decimal:
    """The least any request reserves: the limit on a reply at the output price."""
    return settings.reply_limit * settings.output_price / MILLION


class LedgerError(Exception):
    """The ledger cannot be opened where the settings put it."""


class OverLimit(Exception):
    """A reservation would take a total past its limit. `which` is `visitor` or `service`."""

    def __init__(self, which: str) -> None:
        super().__init__(f"the {which}'s limit for the day would be passed")
        self.which = which


@dataclass(frozen=True)
class Reservation:
    day: str
    visitor: str
    amount: Decimal


@dataclass(frozen=True)
class Totals:
    visitor: Decimal
    service: Decimal


class Ledger:
    """The day's totals and counts. Use it as a context manager, or close it with `close`."""

    def __init__(self, settings: Settings, clock: Clock = utc_now) -> None:
        directory = settings.data_directory
        # A missing directory is refused, not made: on the hosting platform it is a volume, and
        # totals written anywhere else would not survive the next deployment.
        if not directory.is_dir():
            raise LedgerError(f"DATA_DIRECTORY is not a directory: {directory}")
        self._settings = settings
        self._clock = clock
        self._lock = threading.Lock()
        # Transactions are begun and ended here, not by the module.
        self._db = sqlite3.connect(directory / FILE, isolation_level=None)
        # What is deleted is overwritten, so the day before's key and stored forms are not left
        # in the file's free space when the day ends.
        (overwrites,) = self._db.execute("PRAGMA secure_delete = ON").fetchone()
        if overwrites != 1:
            self._db.close()
            raise LedgerError("this SQLite cannot overwrite what it deletes (PRAGMA secure_delete)")
        self._db.executescript(_SCHEMA)

    def close(self) -> None:
        self._db.close()

    def __enter__(self) -> Ledger:
        return self

    def __exit__(self, *exception: object) -> None:
        self.close()

    def begin_today(self) -> None:
        """Begins today if it has not begun, so that after midnight UTC the day before's key,
        totals and counts are deleted now and not at the next request. The service calls this on
        a timer."""
        with self._transaction():
            pass

    def visitor(self, address: str) -> str:
        """The stored form of a network address for today: a digest of the address with the
        day's key. One address has one stored form, however it is written."""
        with self._transaction() as (day, key):
            return digest(key, address)

    def totals(self, address: str) -> Totals:
        """Today's total for the visitor at `address`, and for the service."""
        with self._transaction() as (day, key):
            return Totals(self._visitor_total(day, digest(key, address)), self._service_total(day))

    def check(self, address: str, amount: Decimal) -> None:
        """Raises OverLimit if reserving `amount` for the visitor at `address` would take either
        total past its limit. The service's limit is checked first, because it holds for every
        visitor."""
        with self._transaction() as (day, key):
            self._check(day, digest(key, address), amount)

    def reserve(self, address: str, amount: Decimal) -> Reservation:
        """Adds `amount` to both totals, or raises OverLimit and adds nothing."""
        with self._transaction() as (day, key):
            visitor = digest(key, address)
            self._check(day, visitor, amount)
            self._add(day, visitor, amount)
            return Reservation(day, visitor, amount)

    def settle(self, reservation: Reservation, usage: Usage | None) -> Decimal:
        """Replaces the reservation by the cost of what the provider reported, or keeps it when
        it reported nothing. Returns what the request is charged. A reservation from a day that
        has ended changes nothing, because that day's totals are gone."""
        charged = reservation.amount if usage is None else cost(usage, self._settings)
        with self._transaction() as (day, key):
            if reservation.day == day:
                self._add(day, reservation.visitor, charged - reservation.amount)
        return charged

    def take_tool_call(self, server: str) -> bool:
        """Counts one call to the tool server at the address `server`, unless today's calls to
        it have reached the limit, when it counts nothing and returns False."""
        with self._transaction() as (day, key):
            calls = self._tool_calls(day, server)
            if calls >= self._settings.tool_calls_per_day:
                return False
            self._db.execute(
                "INSERT INTO tool (day, server, calls) VALUES (?, ?, 1) "
                "ON CONFLICT (day, server) DO UPDATE SET calls = calls + 1",
                (day, server),
            )
            return True

    def tool_calls(self, server: str) -> int:
        """Today's calls to the tool server at the address `server`."""
        with self._transaction() as (day, key):
            return self._tool_calls(day, server)

    def tool_calls_spent(self, server: str) -> bool:
        """Whether today's calls to the tool server have reached the limit."""
        return self.tool_calls(server) >= self._settings.tool_calls_per_day

    @contextlib.contextmanager
    def _transaction(self) -> Iterator[tuple[str, bytes]]:
        """One transaction, in which today has begun: it gives today and its key."""
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                yield self._today()
            except BaseException:
                self._db.execute("ROLLBACK")
                raise
            self._db.execute("COMMIT")

    def _today(self) -> tuple[str, bytes]:
        """Today, by the clock, in UTC, and its key. When the day kept is not today, everything
        kept for it is deleted and today begins with a new key and nothing spent."""
        now = self._clock()
        if now.tzinfo is None:
            raise ValueError("the clock must give an aware time")
        today = now.astimezone(UTC).date().isoformat()
        row = self._db.execute("SELECT day, key FROM day").fetchone()
        if row is not None and row[0] == today:
            return today, row[1]
        for table in ("day", "visitor", "tool"):
            self._db.execute(f"DELETE FROM {table}")
        key = secrets.token_bytes(32)
        self._db.execute("INSERT INTO day (day, key, service) VALUES (?, ?, '0')", (today, key))
        return today, key

    def _check(self, day: str, visitor: str, amount: Decimal) -> None:
        if self._service_total(day) + amount > self._settings.service_daily_limit:
            raise OverLimit(SERVICE)
        if self._visitor_total(day, visitor) + amount > self._settings.visitor_daily_limit:
            raise OverLimit(VISITOR)

    def _add(self, day: str, visitor: str, amount: Decimal) -> None:
        service = self._service_total(day) + amount
        total = self._visitor_total(day, visitor) + amount
        self._db.execute("UPDATE day SET service = ? WHERE day = ?", (str(service), day))
        self._db.execute(
            "INSERT INTO visitor (day, visitor, total) VALUES (?, ?, ?) "
            "ON CONFLICT (day, visitor) DO UPDATE SET total = excluded.total",
            (day, visitor, str(total)),
        )

    def _service_total(self, day: str) -> Decimal:
        (service,) = self._db.execute("SELECT service FROM day WHERE day = ?", (day,)).fetchone()
        return Decimal(service)

    def _visitor_total(self, day: str, visitor: str) -> Decimal:
        row = self._db.execute("SELECT total FROM visitor WHERE day = ? AND visitor = ?", (day, visitor)).fetchone()
        return Decimal(0) if row is None else Decimal(row[0])

    def _tool_calls(self, day: str, server: str) -> int:
        row = self._db.execute("SELECT calls FROM tool WHERE day = ? AND server = ?", (day, server)).fetchone()
        return 0 if row is None else row[0]


def digest(key: bytes, address: str) -> str:
    """A keyed digest of a network address, the same however the address is written: an IPv4
    address reached over IPv6 is the IPv4 address."""
    parsed = ipaddress.ip_address(address)
    if isinstance(parsed, ipaddress.IPv6Address) and parsed.ipv4_mapped is not None:
        parsed = parsed.ipv4_mapped
    return hmac.new(key, str(parsed).encode("ascii"), hashlib.sha256).hexdigest()

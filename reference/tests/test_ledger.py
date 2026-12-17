"""The day's totals: the cost of a request, reserving and correcting, the limits, what survives
a restart, midnight UTC, the stored form of an address, and the day's calls to a tool server."""

from __future__ import annotations

import contextlib
import sqlite3
from datetime import datetime
from decimal import Decimal

import pytest
from conftest import clock

from values_host import ledger, pane
from values_host.ledger import Ledger, LedgerError, OverLimit, Totals
from values_host.provider import Usage
from values_host.settings import Settings

ADDRESS = "192.0.2.1"
OTHER = "198.51.100.2"


def _settings(tmp_path, **changes) -> Settings:
    return Settings(data_directory=tmp_path, **changes)


@pytest.fixture
def opened():
    """Opens a ledger, and closes every ledger opened when the test ends."""
    books: list[Ledger] = []

    def open_ledger(settings: Settings, now=None) -> Ledger:
        books.append(Ledger(settings, now or clock()))
        return books[-1]

    yield open_ledger
    for book in books:
        book.close()


def _rows(tmp_path) -> dict[str, list[tuple]]:
    """Everything the ledger's file holds, table by table."""
    with contextlib.closing(sqlite3.connect(tmp_path / ledger.FILE)) as db:
        return {table: db.execute(f"SELECT * FROM {table}").fetchall() for table in ("day", "visitor", "tool")}


def test_the_cost_of_a_request_is_what_the_prices_give_with_cached_input_charged_once(tmp_path):
    usage = Usage(input=10_000, cached_input=4_000, output=2_000)
    # 6,000 uncached at $0.30, 4,000 cached at $0.03 and 2,000 out at $1.00, per million.
    assert ledger.cost(usage, _settings(tmp_path)) == Decimal("0.00392")
    prices = _settings(tmp_path, input_price=Decimal(2), cached_input_price=Decimal("0.5"), output_price=Decimal(8))
    assert ledger.cost(usage, prices) == Decimal("0.03")
    assert ledger.cost(Usage(0, 0, 0), prices) == 0


def test_the_most_a_request_could_cost_is_its_size_at_the_input_price_and_the_reply_limit_at_the_output_price(
    tmp_path,
):
    settings = _settings(tmp_path)
    plain = pane.plain(settings)
    plain.add_user_message("x" * 402)
    # 402 characters are 100.5 tokens by the host's count; the reply limit is 8,192 tokens.
    assert ledger.most(plain, settings) == Decimal("0.00003015") + Decimal("0.008192")
    assert ledger.least(settings) == Decimal("0.008192")


def test_a_reservation_is_added_to_both_totals_and_replaced_by_the_reported_cost(tmp_path, opened):
    book = opened(_settings(tmp_path), clock())
    reservation = book.reserve(ADDRESS, Decimal("0.01"))
    assert book.totals(ADDRESS) == Totals(Decimal("0.01"), Decimal("0.01"))
    assert book.settle(reservation, Usage(1_000, 0, 100)) == Decimal("0.0004")
    assert book.totals(ADDRESS) == Totals(Decimal("0.0004"), Decimal("0.0004"))


def test_a_request_with_no_usage_reported_leaves_its_reservation_in_both_totals(tmp_path, opened):
    book = opened(_settings(tmp_path), clock())
    reservation = book.reserve(ADDRESS, Decimal("0.01"))
    assert book.settle(reservation, None) == Decimal("0.01")
    assert book.totals(ADDRESS) == Totals(Decimal("0.01"), Decimal("0.01"))


def test_a_reported_cost_above_its_reservation_is_recorded_even_past_a_limit_and_nothing_more_is_reserved(
    tmp_path, opened
):
    """The host counts four characters to a token and the provider can count more. What the
    provider reports is what is charged, so a total can pass its limit by the difference."""
    book = opened(_settings(tmp_path, visitor_daily_limit=Decimal("0.05")), clock())
    reservation = book.reserve(ADDRESS, Decimal("0.04"))
    # 200,000 tokens of input at $0.30 a million.
    assert book.settle(reservation, Usage(200_000, 0, 0)) == Decimal("0.06")
    assert book.totals(ADDRESS) == Totals(Decimal("0.06"), Decimal("0.06"))
    with pytest.raises(OverLimit):
        book.reserve(ADDRESS, Decimal("0.000001"))


def test_a_reservation_that_would_pass_a_limit_is_refused_and_adds_nothing(tmp_path, opened):
    settings = _settings(tmp_path, visitor_daily_limit=Decimal("0.05"), service_daily_limit=Decimal("0.08"))
    book = opened(settings, clock())
    visitor, other, third = ADDRESS, OTHER, "203.0.113.3"
    # Reaching a limit exactly passes nothing.
    book.reserve(visitor, Decimal("0.05"))
    with pytest.raises(OverLimit) as refused:
        book.reserve(visitor, Decimal("0.000001"))
    assert refused.value.which == ledger.VISITOR
    assert book.totals(visitor) == Totals(Decimal("0.05"), Decimal("0.05"))
    # Another visitor is not held by the first one's limit, until the service's is reached.
    book.reserve(other, Decimal("0.03"))
    for anyone in (visitor, other, third):
        with pytest.raises(OverLimit) as refused:
            book.reserve(anyone, Decimal("0.000001"))
        assert refused.value.which == ledger.SERVICE
    assert book.totals(third) == Totals(Decimal(0), Decimal("0.08"))


def test_a_check_raises_as_a_reservation_would_and_adds_nothing(tmp_path, opened):
    book = opened(_settings(tmp_path, visitor_daily_limit=Decimal("0.05")), clock())
    book.check(ADDRESS, Decimal("0.05"))
    assert book.totals(ADDRESS) == Totals(Decimal(0), Decimal(0))
    with pytest.raises(OverLimit):
        book.check(ADDRESS, Decimal("0.050001"))


def test_both_totals_the_tool_counts_and_a_stored_form_survive_closing_and_opening_again(tmp_path, opened):
    settings = _settings(tmp_path)
    now = clock()
    book = opened(settings, now)
    visitor = book.visitor(ADDRESS)
    book.settle(book.reserve(ADDRESS, Decimal("0.02")), Usage(1_000, 500, 10))
    book.reserve(OTHER, Decimal("0.01"))
    book.take_tool_call("https://tools.example/mcp")
    totals = book.totals(ADDRESS)
    book.close()

    book = opened(settings, now)
    assert book.visitor(ADDRESS) == visitor
    assert book.totals(ADDRESS) == totals == Totals(Decimal("0.000175"), Decimal("0.010175"))
    assert book.tool_calls("https://tools.example/mcp") == 1


def test_at_midnight_utc_both_totals_start_again_and_the_stored_form_of_an_address_changes(tmp_path, opened):
    settings = _settings(tmp_path, visitor_daily_limit=Decimal("0.05"))
    now = clock(23, 59)
    book = opened(settings, now)
    before = book.visitor(ADDRESS)
    book.reserve(ADDRESS, Decimal("0.05"))
    book.take_tool_call("https://tools.example/mcp")
    with pytest.raises(OverLimit):
        book.check(ADDRESS, Decimal("0.01"))
    (key_before,) = [row[1] for row in _rows(tmp_path)["day"]]

    now.advance(minutes=1)
    after = book.visitor(ADDRESS)
    assert after != before
    assert book.totals(ADDRESS) == Totals(Decimal(0), Decimal(0))
    book.check(ADDRESS, Decimal("0.05"))
    assert book.tool_calls("https://tools.example/mcp") == 0
    # Nothing of the day before is kept: not its key, not its totals, not its counts.
    rows = _rows(tmp_path)
    assert [row[0] for row in rows["day"]] == ["2026-12-17"]
    assert rows["day"][0][1] != key_before
    assert rows["visitor"] == rows["tool"] == []


def test_the_day_before_s_key_and_stored_forms_are_not_left_in_the_ledger_s_files(tmp_path, opened):
    now = clock(23, 59)
    book = opened(_settings(tmp_path), now)
    addresses = (ADDRESS, OTHER, "203.0.113.3")
    forms = [book.visitor(address).encode() for address in addresses]
    for address in addresses:
        book.settle(book.reserve(address, Decimal("0.01")), Usage(100, 0, 10))
    (key,) = [row[1] for row in _rows(tmp_path)["day"]]

    def written() -> bytes:
        return b"".join(path.read_bytes() for path in tmp_path.iterdir())

    # The search finds them while the day lasts.
    assert key in written()
    assert all(form in written() for form in forms)
    now.advance(minutes=2)
    book.visitor(ADDRESS)
    assert key not in written()
    assert not any(form in written() for form in forms)


def test_beginning_the_day_deletes_the_day_before_with_no_other_use(tmp_path, opened):
    """The service's timer begins each day, so the day before's key and stored forms go at
    midnight and not at the first request after it."""
    now = clock(23, 59)
    book = opened(_settings(tmp_path), now)
    book.settle(book.reserve(ADDRESS, Decimal("0.01")), Usage(100, 0, 10))
    (before,) = _rows(tmp_path)["day"]
    book.begin_today()
    assert _rows(tmp_path)["day"] == [before]
    now.advance(minutes=2)
    book.begin_today()
    (after,) = _rows(tmp_path)["day"]
    assert after[0] == "2026-12-17" and after[1] != before[1] and after[2] == "0"
    assert _rows(tmp_path)["visitor"] == []


def test_a_reservation_from_a_day_that_has_ended_changes_nothing_today(tmp_path, opened):
    now = clock(23, 59)
    book = opened(_settings(tmp_path), now)
    reservation = book.reserve(ADDRESS, Decimal("0.01"))
    now.advance(minutes=2)
    assert book.settle(reservation, Usage(1_000, 0, 0)) == Decimal("0.0003")
    assert book.totals(ADDRESS) == Totals(Decimal(0), Decimal(0))
    assert _rows(tmp_path)["visitor"] == []


def test_one_address_has_one_stored_form_however_it_is_written(tmp_path, opened):
    book = opened(_settings(tmp_path), clock())
    assert book.visitor("2001:db8::1") == book.visitor("2001:0db8:0:0:0:0:0:1")
    assert book.visitor("::ffff:192.0.2.1") == book.visitor(ADDRESS)
    assert book.visitor(ADDRESS) != book.visitor(OTHER)
    assert len(book.visitor(ADDRESS)) == 64
    with pytest.raises(ValueError):
        book.visitor("not an address")


def test_the_ledger_keeps_no_address_in_a_form_that_can_be_read(tmp_path, opened):
    book = opened(_settings(tmp_path), clock())
    for address in (ADDRESS, "2001:db8::1"):
        book.settle(book.reserve(address, Decimal("0.01")), None)
    book.close()
    for path in tmp_path.iterdir():
        content = path.read_bytes()
        assert ADDRESS.encode() not in content
        assert b"2001:db8" not in content


def test_the_day_s_calls_to_a_tool_server_stop_at_the_limit_and_start_again_the_next_day(tmp_path, opened):
    now = clock(23, 0)
    book = opened(_settings(tmp_path, tool_calls_per_day=3), now)
    server, other = "https://tools.example/mcp", "https://other.example/mcp"
    assert [book.take_tool_call(server) for _ in range(4)] == [True, True, True, False]
    assert book.tool_calls(server) == 3
    assert book.tool_calls_spent(server)
    assert not book.tool_calls_spent(other)
    assert book.take_tool_call(other)
    now.advance(hours=1)
    assert not book.tool_calls_spent(server)
    assert book.take_tool_call(server)


def test_a_data_directory_that_does_not_exist_is_refused_and_not_made(tmp_path):
    missing = tmp_path / "volume"
    with pytest.raises(LedgerError, match="DATA_DIRECTORY is not a directory"):
        Ledger(_settings(missing))
    assert not missing.exists()


def test_a_clock_with_no_time_zone_is_refused(tmp_path, opened):
    book = opened(_settings(tmp_path), lambda: datetime(2026, 12, 16, 12, 0))
    with pytest.raises(ValueError, match="aware"):
        book.visitor(ADDRESS)

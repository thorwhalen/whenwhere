# SPDX-License-Identifier: MIT
"""Unit checks for dates, hours and geo beyond the doctests."""

import datetime as dt

import pytest

from whenwhere import (
    allen,
    day_heading,
    estimate_minutes,
    haversine_km,
    open_at,
    parse_opening_hours,
    plausible_time,
    resolve_year,
    within_trip,
)


def test_within_trip_edges():
    assert within_trip("2028-10-06", "2028-10-06", "2028-10-08").outcome == "met"
    assert within_trip("2028-10-08", "2028-10-06", "2028-10-08").margin == 0
    assert within_trip("2028-10-05", "2028-10-06", "2028-10-08").margin == -1


def test_allen_all_thirteen():
    b = (10, 20)
    cases = {
        (1, 5): "before",
        (1, 10): "meets",
        (5, 15): "overlaps",
        (10, 15): "starts",
        (12, 18): "during",
        (15, 20): "finishes",
        (10, 20): "equals",
        (5, 20): "finished-by",
        (5, 25): "contains",
        (10, 25): "started-by",
        (15, 25): "overlapped-by",
        (20, 25): "met-by",
        (25, 30): "after",
    }
    assert {a: allen(a, b) for a in cases} == cases


def test_resolve_year_leap_day():
    assert resolve_year(2, 29, ref="2026-12-19") == (dt.date(2028, 2, 29), True)


def test_bar_after_midnight_and_wraparound_margin():
    assert plausible_time("02:30", "bar").outcome == "met"
    assert plausible_time("05:00", "bar").outcome == "violated"


def test_opening_hours_past_midnight():
    h = "Fr-Sa 20:00-02:00"
    assert open_at(dt.datetime(2028, 10, 7, 1, 0), h).outcome == "met"  # Saturday 01:00
    assert open_at(dt.datetime(2028, 10, 6, 19, 0), h).outcome == "violated"


def test_opening_hours_later_rule_wins_and_closed_on():
    h = parse_opening_hours("Mo-Su 09:00-17:00; We off")
    assert h[2] == [] and h[3] == [(540, 1020)]
    holiday = lambda d: d == dt.date(2028, 10, 6)  # noqa: E731
    f = open_at(dt.datetime(2028, 10, 6, 10), "Mo-Su 09:00-17:00", closed_on=holiday)
    assert f.outcome == "violated"


def test_unsupported_hours_are_unknown_not_guessed():
    with pytest.raises(ValueError):
        parse_opening_hours("Jan-Mar Mo 10:00-12:00")


def test_distance_and_flight_estimate():
    a, b = (48.8566, 2.3522), (40.4168, -3.7038)  # ~1050 km
    assert 1000 < haversine_km(a, b) < 1100
    t = estimate_minutes(a, b, "flight")
    assert 150 < t["optimistic"] < t["typical"] < 200


def test_unknown_mode():
    with pytest.raises(KeyError):
        estimate_minutes((0, 0), (1, 1), "teleport")


@pytest.mark.parametrize(
    "line,day", [("Day 3", 3), ("DAY 12: Coast", 12), ("Days 1-3", 1)]
)
def test_numbered_headings(line, day):
    assert day_heading(line)["day"] == day

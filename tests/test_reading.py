# SPDX-License-Identifier: MIT
"""Reading dates as people write them, and dating every item of a draft (invented examples)."""

import datetime as dt

import pytest

from whenwhere import (
    complete_dates,
    completeness,
    month_number,
    read_date,
    weekday_number,
)

D = dt.date


@pytest.mark.parametrize(
    "text, expected",
    [
        ("7. Mai", D(2028, 5, 7)),
        ("le 7 mai", D(2028, 5, 7)),
        ("7 de mayo", D(2028, 5, 7)),
        ("7 maggio", D(2028, 5, 7)),
        ("7 de maio", D(2028, 5, 7)),
        ("May 7th", D(2028, 5, 7)),
        ("Sonntag, 7. Mai", D(2028, 5, 7)),
        ("2028-05-07", D(2028, 5, 7)),
        ("8/5", D(2028, 5, 8)),  # 8 May inside the trip, 5 Aug outside
    ],
)
def test_reads_in_six_languages(text, expected):
    assert read_date(text, start="2028-05-01", end="2028-05-12")["date"] == expected


def test_numeric_both_inside_asks():
    r = read_date("03/04", start="2028-03-01", end="2028-04-30")
    assert r["date"] is None and r["ambiguous"]
    assert r["readings"] == ["2028-04-03", "2028-03-04"]
    assert read_date("03/04", start="2028-03-01", end="2028-04-30", order="MDY")[
        "date"
    ] == D(2028, 3, 4)


def test_december_january_turn():
    assert read_date("31 Dec", start="2028-12-29", end="2029-01-03")["date"] == D(
        2028, 12, 31
    )
    assert read_date("2 janvier", start="2028-12-29", end="2029-01-03")["date"] == D(
        2029, 1, 2
    )


def test_weekday_only_and_mismatch():
    r = read_date("Thursday", start="2028-05-01", end="2028-05-07")
    assert r["date"] == D(2028, 5, 4)
    assert read_date("Thursday", start="2028-05-01", end="2028-05-14")["date"] is None
    assert read_date("Friday 4 May 2028")["weekday_ok"] is False


def test_names():
    assert [month_number(w) for w in ("Jänner", "fev", "OUT.", "setiembre")] == [
        1,
        2,
        10,
        9,
    ]
    assert weekday_number("Sonnabend") == 5 and weekday_number("so") is None


def test_completeness_proposes_and_flags():
    draft = [
        {"text": "Breakfast"},
        {"heading": "Day 2"},
        {"text": "Boat", "when": "05/06"},
    ]
    lines, fs = complete_dates(draft, start="2028-05-05", end="2028-06-06")
    assert lines[0]["proposed"] and lines[0]["date"] == "2028-05-05"
    assert (
        lines[2]["date"] == "2028-05-06" and lines[2]["date_readings"]
    )  # ambiguous: under its heading
    assert completeness(fs) == 0.5

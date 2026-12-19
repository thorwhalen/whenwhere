# SPDX-License-Identifier: MIT
"""heading_from_groups: a heading form kept as data, read into what the heading says."""

import re

import pytest

from whenwhere import day_heading, heading_from_groups

#: Invented forms, as a rules file might hold them (pattern with named groups).
FORMS = [
    r"(?i)^days?\s+(?P<day>\d+)(?:\s*(?:-|–|to)\s*(?P<day_end>\d+))?\s*[:\-–]?\s*(?P<label>.*)$",
    r"(?i)^(?:[a-z]+,?\s+)?(?P<dd>\d{1,2})\.?\s+(?P<month>[a-zäéû]+)\.?\s*[:\-–]?\s*(?P<label>.*)$",
    r"^(?P<year>\d{4})-(?P<month>\d{2})-(?P<dd>\d{2})\s*[:\-–]?\s*(?P<label>.*)$",
]


def read(line):
    for f in FORMS:
        if m := re.match(f, line):
            return heading_from_groups(m.groupdict())
    return None


@pytest.mark.parametrize(
    "line",
    [
        "Day 4 - Harbour",
        "Days 2-3: Hill country",
        "Tuesday, 14 March - Night train",
        "2028-10-06 Harbour",
    ],
)
def test_a_form_read_from_data_says_what_the_built_in_reader_says(line):
    want = day_heading(line)
    got = read(line)
    assert got is not None and {k: got[k] for k in want} == want


def test_a_month_reader_can_be_passed_and_numbers_are_months():
    def other(word):
        return {"mai": 5}.get(word.lower())

    m = re.match(FORMS[1], "7. Mai Hafen")
    assert heading_from_groups(m.groupdict(), month_of=other) == {
        "date": (5, 7),
        "label": "Hafen",
    }
    assert heading_from_groups({"month": "13", "dd": "1", "label": ""}) is None


def test_a_date_that_does_not_exist_names_no_day_and_29_february_does():
    assert heading_from_groups({"month": "Feb", "dd": "30", "label": ""}) is None
    assert heading_from_groups({"month": "Feb", "dd": "29", "label": ""})["date"] == (
        2,
        29,
    )


def test_ranges():
    assert heading_from_groups({"day": "3", "day_end": "3", "label": ""}) == {
        "day": 3,
        "label": "",
    }
    assert heading_from_groups(
        {"month": "Dec", "dd": "30", "dd_end": "2", "month_end": "Jan", "label": ""}
    )["date_end"] == (1, 2)
    assert "date_end" not in heading_from_groups(
        {"month": "Mar", "dd": "9", "dd_end": "9", "label": ""}
    )


def test_by_default_a_month_in_another_language_is_read():
    assert heading_from_groups({"month": "mai", "dd": "7", "label": "Hafen"}) == {
        "date": (5, 7),
        "label": "Hafen",
    }

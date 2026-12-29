# SPDX-License-Identifier: MIT
"""A day that no year has gets an answer, with or without a trip window (invented examples).

The reads run in a child process with a time limit, so that a read that never ends fails its
test instead of stopping the suite.
"""

import datetime as dt
import json
import subprocess
import sys

import pytest

from whenwhere import resolve_year

TIMEOUT_S = 20


def _run(*args):
    return subprocess.run(
        [sys.executable, *args], capture_output=True, text=True, timeout=TIMEOUT_S
    )


@pytest.mark.parametrize("text", ["30.2 km", "31/6", "31 June", "30 février", "31.4."])
def test_reading_without_a_window_ends(text):
    code = "import sys, whenwhere; print(whenwhere.read_date(sys.argv[1])['date'])"
    r = _run("-X", "utf8", "-c", code, text)
    assert (r.returncode, r.stdout.strip()) == (0, "None"), r.stderr


def test_dates_command_ends():
    r = _run("-m", "whenwhere", "dates", "a 30.2 km walk, then lunch on 7 May", "--json")
    assert r.returncode == 0, r.stderr
    mentions = {m["text"]: m["date"] for m in json.loads(r.stdout)}
    assert mentions["30.2"] is None and mentions["7 May"].endswith("-05-07")


@pytest.mark.parametrize("prefer", ["future", "past"])
@pytest.mark.parametrize("month, day", [(6, 31), (2, 30), (13, 1), (1, 0)])
def test_resolve_year_raises(prefer, month, day):
    code = (
        "import whenwhere\n"
        f"try: whenwhere.resolve_year({month}, {day}, ref='2028-05-01', prefer={prefer!r})\n"
        "except ValueError as e: print('ValueError')"
    )
    assert _run("-c", code).stdout.strip() == "ValueError"


@pytest.mark.parametrize(
    "ref, prefer, expected",
    [
        ("1896-03-01", "future", dt.date(1904, 2, 29)),  # the longest wait there is
        ("1904-02-28", "past", dt.date(1896, 2, 29)),
        ("2028-02-29", "future", dt.date(2028, 2, 29)),
        ("2026-12-19", "past", dt.date(2024, 2, 29)),
        ("2028-02-29", "past", dt.date(2028, 2, 29)),
    ],
)
def test_leap_day_is_still_found(ref, prefer, expected):
    assert resolve_year(2, 29, ref=ref, prefer=prefer) == (expected, True)

# SPDX-License-Identifier: MIT
"""Turning a matched heading form into what the heading says.

Patterns for day headings can be kept as data (a rule per form, with a plain-words
description and examples, such as ``opsward.datarules.PatternRule``), so the patterns change
without touching code. A rule's pattern names what it found with named groups; this module
reads those groups into the same answer :func:`whenwhere.headings.day_heading` gives:

=============  ============================================================
group          meaning
=============  ============================================================
``day``        a day number ("Day 3")
``day_end``    the last day of a range ("Days 3-5")
``month``      a month, as a name in any language ``month_of`` reads, or a number
``dd``         the day of the month
``month_end``  the month of a range's end (default: ``month``)
``dd_end``     the day of the month of a range's end
``year``       a four-digit year, when written
``label``      what follows: a place, a title
=============  ============================================================

>>> import re
>>> rx = re.compile(r"(?i)^(?P<dd>\\d{1,2})\\s+(?P<month>[a-z]+)\\.?\\s*[-:]?\\s*(?P<label>.*)$")
>>> heading_from_groups(rx.match("14 March - Harbour").groupdict())
{'date': (3, 14), 'label': 'Harbour'}
>>> heading_from_groups(rx.match("31 Juneberry - Harbour").groupdict()) is None
True
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable, Mapping

from whenwhere.words import month_number

#: A leap year, so that 29 February is a date a heading may name.
_CHECK_YEAR = 2000
_STRIP = " -–—:*_,."


def _month(value: str, month_of: Callable[[str], int | None]) -> int | None:
    value = value.strip()
    if value.isdigit():
        n = int(value)
        return n if 1 <= n <= 12 else None
    return month_of(value)


def _valid(month: int, day: int) -> bool:
    try:
        dt.date(_CHECK_YEAR, month, day)
    except ValueError:
        return False
    return True


def heading_from_groups(
    groups: Mapping[str, str | None],
    *,
    month_of: Callable[[str], int | None] | None = None,
) -> dict | None:
    """What a heading says, from a matched form's named groups, or None if it names no real day.

    The answer has the shape of :func:`whenwhere.headings.day_heading`'s: ``{"day",
    "day_end"?, "label"}`` for a numbered day, ``{"date", "date_end"?, "year"?, "label"}`` for a
    dated one (``date`` as ``(month, day)``). A day range that ends where it starts, or
    before, gives no ``day_end``; a date range that ends where it starts gives no ``date_end``
    (one that ends "before" may cross the year end: the caller places it in a year). A month no reader knows, or a date that does not
    exist (31 June), gives None: the form matched, but the line names no day.

    >>> heading_from_groups({"day": "2", "day_end": "4", "label": "Hill country "})
    {'day': 2, 'label': 'Hill country', 'day_end': 4}
    >>> heading_from_groups({"month": "Mar", "dd": "30", "month_end": "Apr", "dd_end": "2", "label": ""})
    {'date': (3, 30), 'label': '', 'date_end': (4, 2)}
    >>> heading_from_groups({"month": "10", "dd": "06", "year": "2028", "label": "Harbour"})
    {'date': (10, 6), 'label': 'Harbour', 'year': 2028}
    >>> heading_from_groups({"month": "Jun", "dd": "31", "label": "x"}) is None
    True
    >>> heading_from_groups({"label": "no day, no date"}) is None
    True
    """
    month_of = month_of or month_number
    g = {k: v for k, v in groups.items() if v not in (None, "")}
    label = (groups.get("label") or "").strip(_STRIP)
    if "day" in g:
        out: dict = {"day": int(g["day"]), "label": label}
        if "day_end" in g and int(g["day_end"]) > out["day"]:
            out["day_end"] = int(g["day_end"])
        return out
    if "month" not in g or "dd" not in g:
        return None
    month = _month(g["month"], month_of)
    if month is None or not _valid(month, int(g["dd"])):
        return None
    out = {"date": (month, int(g["dd"])), "label": label}
    if "year" in g:
        out["year"] = int(g["year"])
    if "dd_end" in g:
        month_end = _month(g["month_end"], month_of) if "month_end" in g else month
        if month_end is None or not _valid(month_end, int(g["dd_end"])):
            return None
        if (month_end, int(g["dd_end"])) != out["date"]:
            out["date_end"] = (month_end, int(g["dd_end"]))
    return out

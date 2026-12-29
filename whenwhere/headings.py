# SPDX-License-Identifier: MIT
"""Reading day headings in itinerary drafts: "Day 3", "Days 2-3: Hill country",
"Tuesday, 14 March", "Mar 9-11", "2028-10-06".

Parsing prose is a different job from checking intervals (``whenwhere.dates``), so it lives
here. :func:`day_heading` says what a heading says (a day number, a date, a range, a label)
and never interprets it; :func:`shift_date` moves a ``MM-DD`` by days in a counting year.
"""

from __future__ import annotations

import datetime as dt
import re

#: The year headings are counted in when none is given: a common year (February has 28 days).
DFLT_COUNTING_YEAR = 2001

_MONTHS = {
    m: i
    for i, m in enumerate(
        (
            "jan",
            "feb",
            "mar",
            "apr",
            "may",
            "jun",
            "jul",
            "aug",
            "sep",
            "oct",
            "nov",
            "dec",
        ),
        start=1,
    )
}
#: "Day 4 - 5 km walk" is day 4, not days 4 to 5: a unit after the second number unmakes the range.
UNITS = r"(?:h|hrs?|hours?|km|kms|mi|miles?|mins?|minutes?|nights?|pm|am)"
_UNIT = rf"(?!\s*{UNITS}\b)"
_DAY = re.compile(
    rf"^days?\s+(\d+)(?:\s*(?:[-–—]|to|&|and)\s*(?:days?\s+)?(\d+){_UNIT})?\b\s*[:.\-–—]*\s*(.*)$",
    re.IGNORECASE,
)
_WEEKDAY = r"(?:(?:mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun)(?:day|nesday|sday|urday)?\.?,?\s+)?"
#: A month as written, whole: "Mar", "March", "Sept." (never "Marigold", "Maybe", "Junebug").
_MONTH = (
    r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?"
    r"|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)(?![a-z])\.?"
)
_DD = r"(\d{1,2})(?:st|nd|rd|th)?"
_DATE_HEADINGS = (
    re.compile(  # Mar 9, Mar 9-11, Mar 30 - Apr 2
        rf"^{_WEEKDAY}{_MONTH}\s+{_DD}(?:\s*(?:[-–—]|to)\s*(?:{_MONTH}\s+)?{_DD})?\b,?"
        r"(?:\s+\d{4}\b)?\s*[:.\-–—,]*\s*(.*)$",
        re.IGNORECASE,
    ),
    re.compile(  # 9 Mar, 9-11 Mar
        rf"^{_WEEKDAY}{_DD}(?:\s*(?:[-–—]|to)\s*{_DD})?\s+{_MONTH}\b,?"
        r"(?:\s+\d{4}\b)?\s*[:.\-–—,]*\s*(.*)$",
        re.IGNORECASE,
    ),
    re.compile(r"^\d{4}-(\d{2})-(\d{2})\b\s*[:.\-–—,]*\s*(.*)$"),  # 2028-10-06
)
#: A dated line in a bullet is a heading only when its text after the date is this short.
MAX_BULLET_HEADING_WORDS = 4
#: A dated line is a heading only when what follows the date reads as a heading, not a
#: sentence: this short, no final full stop, not starting with a verb or a pronoun.
MAX_DATED_HEADING_WORDS = 8
_SENTENCE_START = frozenset(
    "is are was were will would could should can has have had we they you i it he she "
    "there this that".split()
)


def _reads_as_heading(label: str) -> bool:
    words = label.split()
    return not label.endswith((".", "!", "?")) and not (
        words and words[0].casefold().strip(",") in _SENTENCE_START
    )


def _ordinal(month: int, day: int, year: int = DFLT_COUNTING_YEAR) -> int:
    return dt.date(year, month, day).toordinal()


def shift_date(mmdd: str, days: int, *, year: int = DFLT_COUNTING_YEAR) -> str:
    """A day's ``MM-DD`` moved by ``days``, counted in ``year``.

    >>> shift_date("12-30", 3), shift_date("10-06", -2), shift_date("02-28", 1)
    ('01-02', '10-04', '03-01')
    >>> shift_date("02-28", 1, year=2028)
    '02-29'
    """
    month, day = (int(x) for x in mmdd.split("-"))
    moved = dt.date.fromordinal(_ordinal(month, day, year) + days)
    return f"{moved.month:02d}-{moved.day:02d}"


def day_heading(line: str, *, bullet: bool = False) -> dict | None:
    """What a day heading says, or None: ``{"day", "day_end"?, "date"?, "date_end"?, "label"}``.

    Numbered ("Day 3", "Days 2-3: Hill country") gives ``day``; dated ("Mar 9 Harbour",
    "Tuesday, 14 March", "Mar 9-11 Uplands", "2028-10-06") gives ``date`` as ``(month, day)``
    and no ``day``: the caller numbers it from the first dated heading. A dated line in a
    bullet counts only when what follows the date is short (``MAX_BULLET_HEADING_WORDS``).

    >>> h = day_heading("Days 2–3: Hill country")
    >>> h["day"], h["day_end"]
    (2, 3)
    >>> day_heading("Tuesday, 14 March – Night train")["date"]
    (3, 14)
    >>> day_heading("Mar 9-11 Uplands")["date_end"], day_heading("Mar 9 Harbour")["label"]
    ((3, 11), 'Harbour')
    >>> day_heading("Marigold walk") is None
    True
    >>> [day_heading(x) for x in ("Marigold Inn, 2 nights", "Mar 9 is when we land.", "Junebug cafe")]
    [None, None, None]
    >>> day_heading("Day 4 - 5 km walk to the lighthouse")
    {'day': 4, 'label': '5 km walk to the lighthouse'}
    """
    text = line.strip().strip(" \t#*_")
    if m := _DAY.match(text):
        out = {"day": int(m[1]), "label": m[3].strip(" -–—:*_")}
        if m[2] and int(m[2]) > int(m[1]):
            out["day_end"] = int(m[2])
        return out
    for i, rx in enumerate(_DATE_HEADINGS):
        if not (m := rx.match(text)):
            continue
        g = m.groups()
        try:
            if i == 0:  # month day [- [month] day]
                month, day = _MONTHS[g[0][:3].lower()], int(g[1])
                end = (
                    (_MONTHS[g[2][:3].lower()] if g[2] else month, int(g[3]))
                    if g[3]
                    else None
                )
                label = g[4]
            elif i == 1:  # day [- day] month
                month, day = _MONTHS[g[2][:3].lower()], int(g[0])
                end = (month, int(g[1])) if g[1] else None
                label = g[3]
            else:  # ISO
                month, day, end, label = int(g[0]), int(g[1]), None, g[2]
            _ordinal(month, day)
            if end:
                _ordinal(*end)
        except (KeyError, ValueError):
            return None
        label = label.strip(" -–—:*_")
        words = label.split()
        if bullet and len(words) > MAX_BULLET_HEADING_WORDS:
            return None
        if len(words) > MAX_DATED_HEADING_WORDS or not _reads_as_heading(label):
            return None
        out = {"date": (month, day), "label": label}
        if end and end != (month, day):
            out["date_end"] = end
        return out
    return None

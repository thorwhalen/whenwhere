# SPDX-License-Identifier: MIT
"""Dates: half-open intervals, Allen's relations, and the date checks.

Conventions (the temporal-reasoning skill states them for agents):

- A span of days written ``start`` to ``end`` (both inclusive, as people write trips) is the
  half-open interval ``[start, end + 1 day)``. Half-open intervals tile without overlaps or
  gaps, so "the day after the trip" is exactly ``end + 1``.
- Comparisons return a margin, not a bare bool: :func:`within_trip` says how many days inside
  (positive) or outside (negative) the trip a date sits.
- Never guess a year silently: :func:`resolve_year` returns the candidate *and* whether it
  had to choose.

The day-heading reader (:func:`day_heading`, :func:`shift_date`) reads the headings people
write in itinerary drafts: "Day 3", "Days 2-3: Hill country", "Tuesday, 14 March", "Mar 9-11",
"2028-10-06".
"""

from __future__ import annotations

import datetime as dt
import re

from whenwhere.base import ERROR, MET, UNKNOWN, VIOLATED, WARNING, Finding

DAY = dt.timedelta(days=1)

# --------------------------------------------------------------------------- intervals


def as_date(x) -> dt.date:
    """A ``date`` from a ``date``, a ``datetime`` or an ISO string.

    >>> as_date("2028-10-06"), as_date(dt.datetime(2028, 10, 6, 23, 59))
    (datetime.date(2028, 10, 6), datetime.date(2028, 10, 6))
    """
    if isinstance(x, dt.datetime):
        return x.date()
    if isinstance(x, dt.date):
        return x
    if isinstance(x, str):
        return dt.date.fromisoformat(x[:10])
    raise TypeError(f"not a date: {x!r}")


def day_span(start, end) -> tuple[dt.date, dt.date]:
    """The half-open interval of the days ``start`` to ``end`` inclusive.

    >>> day_span("2028-10-06", "2028-10-08")
    (datetime.date(2028, 10, 6), datetime.date(2028, 10, 9))
    """
    start, end = as_date(start), as_date(end)
    if end < start:
        raise ValueError(f"end {end} is before start {start}")
    return start, end + DAY


ALLEN_RELATIONS = (
    "before", "meets", "overlaps", "starts", "during", "finishes", "equals",
    "finished-by", "contains", "started-by", "overlapped-by", "met-by", "after",
)  # fmt: skip


def allen(a: tuple, b: tuple) -> str:
    """Allen's relation of half-open interval ``a`` to ``b`` (any comparable endpoints).

    >>> allen((1, 3), (3, 5)), allen((1, 4), (3, 5)), allen((3, 4), (1, 5)), allen((1, 5), (1, 5))
    ('meets', 'overlaps', 'during', 'equals')
    >>> allen((6, 7), (1, 5)), allen((1, 5), (2, 3))
    ('after', 'contains')
    """
    (a0, a1), (b0, b1) = a, b
    if a1 < b0:
        return "before"
    if a1 == b0:
        return "meets"
    if b1 < a0:
        return "after"
    if b1 == a0:
        return "met-by"
    if (a0, a1) == (b0, b1):
        return "equals"
    if a0 == b0:
        return "starts" if a1 < b1 else "started-by"
    if a1 == b1:
        return "finishes" if a0 > b0 else "finished-by"
    if b0 < a0 and a1 < b1:
        return "during"
    if a0 < b0 and b1 < a1:
        return "contains"
    return "overlaps" if a0 < b0 else "overlapped-by"


# --------------------------------------------------------------------------- checks


def within_trip(
    date, start, end, *, subject: str = "", severity: str = ERROR
) -> Finding:
    """Is ``date`` one of the trip's days (``start`` to ``end``, inclusive)?

    The margin is in days: the distance to the nearer edge, negative outside.

    >>> within_trip("2028-10-07", "2028-10-06", "2028-10-11").margin
    1
    >>> f = within_trip("2028-10-13", "2028-10-06", "2028-10-11")
    >>> f.outcome, f.margin, f.message
    ('violated', -2, '2028-10-13 is 2 day(s) after the trip ends (2028-10-11)')
    """
    if date is None:
        return Finding("within-trip", subject, UNKNOWN, WARNING, "no date to check")
    d, s, e = as_date(date), as_date(start), as_date(end)
    ev = {"date": d.isoformat(), "start": s.isoformat(), "end": e.isoformat()}
    if d < s:
        gap = (s - d).days
        return Finding("within-trip", subject, VIOLATED, severity,
                       f"{d} is {gap} day(s) before the trip starts ({s})",
                       -gap, "days", ev)  # fmt: skip
    if d > e:
        gap = (d - e).days
        return Finding("within-trip", subject, VIOLATED, severity,
                       f"{d} is {gap} day(s) after the trip ends ({e})",
                       -gap, "days", ev)  # fmt: skip
    margin = min((d - s).days, (e - d).days)
    return Finding("within-trip", subject, MET, severity, "", margin, "days", ev)


#: How far from the reference date a date may sit before it looks like a typo.
DFLT_MAX_PAST = dt.timedelta(days=365 * 25)
DFLT_MAX_FUTURE = dt.timedelta(days=365 * 3)


def plausible_date(
    date,
    *,
    ref=None,
    max_past: dt.timedelta | None = DFLT_MAX_PAST,
    max_future: dt.timedelta | None = DFLT_MAX_FUTURE,
    subject: str = "",
    severity: str = WARNING,
) -> Finding:
    """Is ``date`` within a plausible window around ``ref`` (default: today)?

    Old dates are fine (past trips are real data); the default window only catches typos such
    as a wrong century or a year off by ten. ``None`` for a bound removes it.

    >>> plausible_date("2028-10-06", ref="2026-12-19").outcome
    'met'
    >>> f = plausible_date("2072-10-06", ref="2026-12-19")
    >>> f.outcome, f.message.split(" (")[0]
    ('violated', '2072-10-06 is 16728 day(s) in the future')
    """
    d = as_date(date)
    r = as_date(ref) if ref is not None else dt.date.today()
    ev = {"date": d.isoformat(), "ref": r.isoformat()}
    delta = (d - r).days
    if max_future is not None and delta > max_future.days:
        return Finding("plausible-date", subject, VIOLATED, severity,
                       f"{d} is {delta} day(s) in the future (limit {max_future.days})",
                       max_future.days - delta, "days", ev)  # fmt: skip
    if max_past is not None and -delta > max_past.days:
        return Finding("plausible-date", subject, VIOLATED, severity,
                       f"{d} is {-delta} day(s) in the past (limit {max_past.days})",
                       max_past.days + delta, "days", ev)  # fmt: skip
    return Finding("plausible-date", subject, MET, severity, "", None, "days", ev)


def resolve_year(
    month: int, day: int, *, ref, prefer: str = "future"
) -> tuple[dt.date, bool]:
    """The date of ``month``/``day`` nearest ``ref``, and whether a choice had to be made.

    ``prefer="future"`` picks the next occurrence on or after ``ref`` (a trip being planned);
    ``"past"`` the last one on or before it (a trip being recorded). The bool is always
    ``True`` (a year was chosen, not read) so a caller can surface the choice; it exists so
    no code path forgets that.

    >>> resolve_year(3, 9, ref="2026-12-19")
    (datetime.date(2027, 3, 9), True)
    >>> resolve_year(12, 1, ref="2026-12-19", prefer="past")
    (datetime.date(2026, 12, 1), True)
    """
    r = as_date(ref)
    if prefer not in ("future", "past"):
        raise ValueError(f"prefer must be 'future' or 'past', not {prefer!r}")
    for year in (r.year, r.year + 1) if prefer == "future" else (r.year, r.year - 1):
        try:
            cand = dt.date(year, month, day)
        except ValueError:  # 29 February in a common year
            continue
        if (cand >= r) if prefer == "future" else (cand <= r):
            return cand, True
    step = 1 if prefer == "future" else -1
    year = r.year + 2 * step
    while True:  # only 29 February gets here
        try:
            return dt.date(year, month, day), True
        except ValueError:
            year += step


# --------------------------------------------------------------------------- headings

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
_UNIT = r"(?!\s*(?:h|hrs?|hours?|km|kms|mi|miles?|mins?|minutes?|nights?|pm|am)\b)"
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

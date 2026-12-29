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

Reading day headings in drafts lives in :mod:`whenwhere.headings`.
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


#: The longest wait for a 29 February (1896 to 1904, as 1900 was a common year).
_LEAP_GAP_YEARS = 8


def resolve_year(
    month: int, day: int, *, ref, prefer: str = "future"
) -> tuple[dt.date, bool]:
    """The date of ``month``/``day`` nearest ``ref``, and whether a choice had to be made.

    ``prefer="future"`` picks the next occurrence on or after ``ref`` (a trip being planned);
    ``"past"`` the last one on or before it (a trip being recorded). The bool is always
    ``True`` (a year was chosen, not read) so a caller can surface the choice; it exists so
    no code path forgets that. A day that no year has (31 June) raises ``ValueError``.

    >>> resolve_year(3, 9, ref="2026-12-19")
    (datetime.date(2027, 3, 9), True)
    >>> resolve_year(12, 1, ref="2026-12-19", prefer="past")
    (datetime.date(2026, 12, 1), True)
    >>> resolve_year(6, 31, ref="2026-12-19")
    Traceback (most recent call last):
        ...
    ValueError: no year within 8 years after 2026-12-19 has month 6, day 31
    """
    r = as_date(ref)
    if prefer not in ("future", "past"):
        raise ValueError(f"prefer must be 'future' or 'past', not {prefer!r}")
    step = 1 if prefer == "future" else -1
    for k in range(_LEAP_GAP_YEARS + 1):
        try:
            cand = dt.date(r.year + step * k, month, day)
        except ValueError:  # 29 February in a common year, or a day no year has
            continue
        if (cand >= r) if prefer == "future" else (cand <= r):
            return cand, True
    side = "after" if prefer == "future" else "before"
    raise ValueError(
        f"no year within {_LEAP_GAP_YEARS} years {side} {r} has month {month}, day {day}"
    )

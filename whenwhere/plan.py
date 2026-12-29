# SPDX-License-Identifier: MIT
"""Plan-level validation: over the whole itinerary, are the dates and places all present,
clear and confirmed, and did the reading miss anything the source says?

Line-by-line checks (:mod:`whenwhere.itinerary`) say whether each item is right. These say
whether the plan is complete:

- :func:`check_dated`: every item has a date, and an inferred or proposed one is confirmed;
- :func:`check_placed`: every activity has a place, with coordinates for the distance checks;
- :func:`check_day_coverage`: no day of the trip is empty (an empty day often means a heading
  or a date the reader missed); an overnight item is on both its days;
- :func:`check_source_dates`: every date the source text mentions is carried by some item
  (:func:`whenwhere.mentions.find_dates`), so a date the extraction missed comes back as a
  finding instead of a silent gap.

This is the step that makes a missed date cheap upstream: an extractor tuned for precision
can afford to miss, because the miss is caught here. :func:`validate_plan` runs these with
the line checks.

>>> it = {"start": "2028-05-06", "end": "2028-05-08", "items": [
...     {"id": "1", "date": "2028-05-06", "title": "Ferry", "category": "transfer"},
...     {"id": "2", "title": "Harbour walk", "category": "walk",
...      "date": "2028-05-08", "date_source": "inferred", "date_confirmed": False}]}
>>> src = "Ferry on 6 May. Harbour walk the day after the concert. 7 May: vineyard lunch."
>>> [(f.check, f.subject, f.outcome) for f in validate_plan(it, source=src, ref="2026-12-19")
...  if f.outcome != "met"]  # doctest: +NORMALIZE_WHITESPACE
[('dated', 'item 2 (Harbour walk)', 'unknown'),
 ('placed', 'item 1 (Ferry)', 'unknown'),
 ('placed', 'item 2 (Harbour walk)', 'unknown'),
 ('day-coverage', '2028-05-07', 'violated'),
 ('source-dates', 'the day after the concert', 'unknown'),
 ('source-dates', '7 May', 'violated')]
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterable, Mapping

from whenwhere.base import ERROR, INFO, MET, UNKNOWN, VIOLATED, WARNING, Finding
from whenwhere.dates import as_date
from whenwhere.geo import has_coordinates
from whenwhere.itinerary import (
    DFLT_CHECKS,
    DFLT_EXEMPT_CATEGORIES,
    DFLT_SPANNING_CATEGORIES,
    DFLT_TRANSIT_CATEGORIES,
    _category,
    _day,
    _exempt,
    _item_unread,
    _items,
    _not_checked,
    _subject,
    _TRIP_FIELDS,
    _unread,
    validate,
)
from whenwhere.mentions import find_dates

#: Date sources that need a person's confirmation (see :mod:`whenwhere.completeness`).
UNCONFIRMED_SOURCES = frozenset({"inferred", "proposed"})


def _last_day(item: Mapping) -> dt.date | None:
    """The day the item ends: its ``end_date`` when that can be read and is not before its
    ``date``, else its ``date``."""
    first = _day(item)
    if first is None or not item.get("end_date") or _item_unread(item, "end_date"):
        return first
    return max(first, as_date(item["end_date"]))


def _days_carried(it: Mapping, spanning_categories: Iterable[str]):
    """``(days, longer)``: the days that have an item, and the items of more than one day as
    ``(first, last, spans, item)``. A note's or a marker's ``end_date`` counts for nothing."""
    spanning = {c.casefold() for c in spanning_categories}
    days, longer = set(), []
    for item in _items(it):
        first, last = _day(item), _last_day(item)
        if first is None:
            continue
        days.add(first)
        category = _category(item).strip()
        if first == last or category in DFLT_EXEMPT_CATEGORIES:
            continue
        spans = category in spanning
        if spans and category in DFLT_TRANSIT_CATEGORIES:
            days.add(
                last
            )  # the arrival; a cruise that ends may hide a missed flight home
        longer.append((first, last, spans, item))
    return days, longer


def _maybe_carried(check: str, subject: str, day: dt.date, longer, evidence=None):
    """The ``unknown`` finding for a day with no item of its own that lies inside a cruise, or
    on which a cruise or a stay ends; None for any other."""
    for first, last, spans, item in longer:
        if spans and first < day < last:
            why = f"it lies inside {_subject(item)} ({first} to {last})"
        elif day == last:
            why = f"{_subject(item)} ends on it"
        else:
            continue
        return Finding(check, subject, UNKNOWN, WARNING,
                       f"no item of its own on {day}, but {why}", evidence=dict(evidence or {}))  # fmt: skip
    return None


def check_dated(it: Mapping, *, severity: str = ERROR) -> list[Finding]:
    """Every item has a date; an inferred or proposed date is ``unknown`` until confirmed."""
    out = []
    for item in _items(it):
        s = _subject(item)
        src = item.get("date_source")
        if not item.get("date"):
            out.append(Finding("dated", s, VIOLATED, severity, "no date"))
        elif why := _item_unread(item, "date"):
            out.append(_not_checked("dated", s, why))
        elif src in UNCONFIRMED_SOURCES and not item.get("date_confirmed"):
            why = (item.get("inferred") or {}).get("reason") or item.get(
                "date_basis", ""
            )
            out.append(Finding("dated", s, UNKNOWN, WARNING,
                               f"{item['date']} is {src}, not confirmed" + (f": {why}" if why else ""),
                               evidence={"source": src}))  # fmt: skip
        else:
            out.append(Finding("dated", s, MET, INFO, item["date"]))
    return out


def check_placed(
    it: Mapping, *, exempt_categories: Iterable[str] = DFLT_EXEMPT_CATEGORIES
) -> list[Finding]:
    """Every activity has a place, and the place has coordinates (else distances go unchecked)."""
    exempt = {c.lower() for c in exempt_categories}
    out = []
    for item in _items(it):
        if _exempt(item, exempt):
            continue
        s, place = _subject(item), item.get("place")
        if why := _item_unread(item, "category"):
            out.append(_not_checked("placed", s, why))
        elif not place:
            out.append(Finding("placed", s, UNKNOWN, WARNING, "no place"))
        elif not has_coordinates(place):
            out.append(Finding("placed", s, UNKNOWN, INFO, "place has no coordinates"))
        else:
            out.append(Finding("placed", s, MET, INFO, "placed"))
    return out


def _dates_unread(check: str, it: Mapping) -> list[Finding]:
    """The items whose date cannot be read: each may be on any day, so no day is surely empty."""
    return [
        _not_checked(check, _subject(i), why)
        for i in _items(it)
        if (why := _item_unread(i, "date"))
    ]


def _maybe_missed(check: str, subject: str, evidence: Mapping | None = None) -> Finding:
    return Finding(check, subject, UNKNOWN, WARNING,
                   "no item is seen on this day, but the date of one cannot be read",
                   evidence=dict(evidence or {}))  # fmt: skip


def check_day_coverage(
    it: Mapping,
    *,
    severity: str = WARNING,
    spanning_categories: Iterable[str] = DFLT_SPANNING_CATEGORIES,
) -> list[Finding]:
    """Each day of the trip has at least one item; an empty day may be a missed date.

    Travel is also on the day of its ``end_date``. A day inside an item of
    ``spanning_categories`` ("day 2 of the cruise") is ``unknown``, and so is the last day of
    any longer item, as more may happen on it than the end of a cruise or a check-out. A hotel
    does not plan the days between."""
    if not it.get("start") or not it.get("end"):
        return []
    if why := _unread(it, _TRIP_FIELDS):
        return [_not_checked("day-coverage", "itinerary", why)]
    start, end = as_date(it["start"]), as_date(it["end"])
    days, longer = _days_carried(it, spanning_categories)
    lost = _dates_unread("day-coverage", it)
    out = [*lost]
    for k in range((end - start).days + 1):
        d = start + dt.timedelta(days=k)
        if d in days:
            out.append(Finding("day-coverage", d.isoformat(), MET, INFO, "has items"))
        elif maybe := _maybe_carried("day-coverage", d.isoformat(), d, longer):
            out.append(maybe)
        elif lost:
            out.append(_maybe_missed("day-coverage", d.isoformat()))
        else:
            out.append(Finding("day-coverage", d.isoformat(), VIOLATED, severity,
                               "no item on this day: was a date missed?"))  # fmt: skip
    return out


def check_source_dates(
    it: Mapping,
    *,
    source: str | None = None,
    locale: str | None = None,
    min_confidence: str = "low",
    severity: str = WARNING,
    spanning_categories: Iterable[str] = DFLT_SPANNING_CATEGORIES,
) -> list[Finding]:
    """Every date the ``source`` text mentions is carried by an item (no ``source``: no
    findings). A mention no item carries is ``violated`` (a likely miss); an ambiguous or
    relative one is ``unknown``, with what it needs, as is a day that may belong to a longer
    item (see :func:`check_day_coverage`); one outside the trip is flagged."""
    if not source:
        return []
    if why := _unread(it, _TRIP_FIELDS):
        return [_not_checked("source-dates", "itinerary", why)]
    start, end = it.get("start") or None, it.get("end") or None
    carried, longer = _days_carried(it, spanning_categories)
    lost = _dates_unread("source-dates", it)
    out = [*lost]
    for m in find_dates(source, start=start, end=end, locale=locale,
                        min_confidence=min_confidence):  # fmt: skip
        ev = {k: m[k] for k in ("span", "kind", "confidence", "basis", "readings")}
        subj = m["text"]
        if m["date"] is None:
            need = ("the date it counts from" if m["kind"] == "relative"
                    else "which reading is meant" if m["ambiguous"] else "a resolvable date")  # fmt: skip
            out.append(Finding("source-dates", subj, UNKNOWN, INFO if m["kind"] == "relative" else WARNING,
                               f"not resolved: needs {need}", evidence=ev))  # fmt: skip
            continue
        d = as_date(m["date"])
        if start and end and not (as_date(start) <= d <= as_date(end)):
            out.append(Finding("source-dates", subj, VIOLATED, severity,
                               f"{d} is outside the trip", evidence=ev))  # fmt: skip
        elif d in carried:
            out.append(
                Finding(
                    "source-dates", subj, MET, INFO, f"{d} is in the plan", evidence=ev
                )
            )
        elif maybe := _maybe_carried("source-dates", subj, d, longer, ev):
            out.append(maybe)
        elif lost:
            out.append(_maybe_missed("source-dates", subj, ev))
        else:
            out.append(Finding("source-dates", subj, VIOLATED, severity,
                               f"the source mentions {d}, and no item is on that day: missed?",
                               evidence=ev))  # fmt: skip
    return out


#: The plan-level checks, run after the line checks by :func:`validate_plan`.
PLAN_CHECKS = (check_dated, check_placed, check_day_coverage, check_source_dates)


def validate_plan(
    it: Mapping, *, checks=DFLT_CHECKS + PLAN_CHECKS, **params
) -> list[Finding]:
    """The line checks and the plan-level checks together; ``source=`` adds the missed-date
    check against the text the plan was read from."""
    return validate(it, checks=checks, **params)

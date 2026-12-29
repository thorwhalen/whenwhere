# SPDX-License-Identifier: MIT
"""Itinerary feasibility: run the date, time, place and travel checks over a whole trip.

An itinerary is plain data (JSON-ready), so an agent, a planner or a test can build one::

    {
      "start": "2028-10-06", "end": "2028-10-11",
      "days": {"2028-10-07": {"base": {"name": "Coastal town", "lat": -29.9, "lon": -71.25}}},
      "items": [
        {"id": "3", "date": "2028-10-07", "start": "10:00", "end": "12:00",
         "title": "Town museum", "category": "museum",
         "place": {"name": "Town museum", "lat": -29.91, "lon": -71.25},
         "opening_hours": "Tu-Su 10:00-17:00", "mode": "walk"}
      ]
    }

Item fields, all optional except ``id``: ``date`` (ISO), ``end_date`` (an item that ends on a
later day, such as an overnight flight), ``start`` / ``end`` (local ``HH:MM``), ``category``,
``place``, ``opening_hours`` (OSM syntax), ``mode`` (how the traveller reaches this item from
the previous one). A day's ``base`` is where the traveller sleeps or is based that day.

:func:`validate` runs every check in :data:`DFLT_CHECKS` and returns their findings. Each
check is a plain function ``(itinerary, **params) -> list[Finding]``: pass ``checks=`` to
choose them, and keyword arguments to tune them (a check takes the parameters it names and
ignores the rest). Items whose category is in ``exempt_categories`` (markers, comments,
notes) are skipped by the time and place checks, so a note that only marks a moment is not
mistaken for an activity.

A date, a time or a mode that cannot be read ("9am", "7 Oct", "metro") does not stop the
others: each check that needed it says ``unknown`` for that item or leg, and :func:`validate`
names each field that a chosen check needed once, as a violation of ``fields``.
"""

from __future__ import annotations

import datetime as dt
import inspect
from collections.abc import Callable, Iterable, Mapping

from whenwhere.base import ERROR, MET, UNKNOWN, VIOLATED, WARNING, Finding
from whenwhere.dates import (
    DFLT_MAX_FUTURE,
    DFLT_MAX_PAST,
    as_date,
    plausible_date,
    within_trip,
)
from whenwhere.geo import (
    DFLT_MODES,
    estimate_minutes,
    has_coordinates,
    haversine_km,
    mode_of,
)
from whenwhere.hours import DFLT_WINDOWS, as_minutes, open_during, plausible_time

#: Categories that mark a moment rather than an activity: no time or place checks.
DFLT_EXEMPT_CATEGORIES = frozenset({"marker", "comment", "note"})
#: Categories that move the traveller: they may be far from the day's base.
DFLT_TRANSIT_CATEGORIES = frozenset(
    {"transfer", "flight", "train", "ferry", "bus", "car", "drive", "transit"}
)
#: Categories of an item that fills the days from its ``date`` to its ``end_date``. Any other
#: (a hotel, a hired car, a pass) is booked for those days and says nothing of what is done.
DFLT_SPANNING_CATEGORIES = (DFLT_TRANSIT_CATEGORIES - {"car"}) | frozenset(
    {
        "cruise",
        "trek",
        "tour",
        "expedition",
        "safari",
        "retreat",
        "festival",
        "conference",
    }
)
#: How far from the day's base an activity may be before it looks like the wrong day.
DFLT_MAX_DAY_RADIUS_KM = 120.0
#: Below this distance a leg with no stated mode is assumed walked; above, driven.
DFLT_WALK_KM = 1.5

Itinerary = Mapping


def _text(x) -> str:
    if not isinstance(x, str):
        raise TypeError(f"not a string: {x!r}")
    return x


#: How a field is read, and what a readable one looks like.
_DATE = (as_date, "an ISO date such as 2028-10-06")
_TIME = (as_minutes, "a time of day such as 09:30")
_TRIP_FIELDS = {"start": _DATE, "end": _DATE}
_ITEM_FIELDS = {
    "date": _DATE,
    "end_date": _DATE,
    "start": _TIME,
    "end": _TIME,
    "category": (_text, "a string"),
    "opening_hours": (_text, "a string"),
}


def _items(it: Itinerary) -> list[Mapping]:
    return list(it.get("items") or [])


def _subject(item: Mapping) -> str:
    title = item.get("title")
    return f"item {item.get('id', '?')}" + (f" ({title})" if title else "")


def _category(item: Mapping) -> str:
    return str(item.get("category") or "").lower()


def _exempt(item: Mapping, exempt_categories) -> bool:
    return _category(item) in exempt_categories


def _part(place, key: str):
    """A place's ``key``; a place written as a string is its name, and a pair has no parts."""
    if isinstance(place, Mapping):
        return place.get(key)
    return place if key == "name" and isinstance(place, str) else None


def _unread(record: Mapping, fields: Mapping[str, tuple]) -> dict[str, str]:
    """Why each written field of ``record`` that cannot be read cannot, by field name."""
    out = {}
    for key, (read, wanted) in fields.items():
        if record.get(key):
            try:
                read(record[key])
            except (ValueError, TypeError):
                out[key] = f"{key} {record[key]!r} is not {wanted}"
    return out


def _item_unread(item: Mapping, *keys: str) -> dict[str, str]:
    return _unread(item, {k: _ITEM_FIELDS[k] for k in keys})


class _NotChecked(Finding):
    """An ``unknown`` finding of a check that needed fields it could not read. Its evidence
    says why, by field (``unread``), and whose fields they are (``of``)."""


def _not_checked(
    check: str, subject: str, why: Mapping[str, str], *, of: str = ""
) -> Finding:
    """The finding for the unread fields in ``why``, ``of`` an item (default: the subject)."""
    return _NotChecked(check, subject, UNKNOWN, WARNING,
                       "not checked: " + "; ".join(why.values()),
                       evidence={"of": of or subject, "unread": dict(why)})  # fmt: skip


def _fields_unread(findings: Iterable[Finding]) -> list[Finding]:
    """One violation for each field that left a check of ``findings`` without an answer."""
    unread = dict.fromkeys(  # in order, each once
        (f.evidence["of"], key, message)
        for f in findings
        if isinstance(f, _NotChecked)
        for key, message in f.evidence["unread"].items()
    )
    return [
        Finding("fields", of, VIOLATED, ERROR, message, evidence={"field": key})
        for of, key, message in unread
    ]


def _day(item: Mapping) -> dt.date | None:
    """The item's date, or None when it has none that can be read."""
    if not item.get("date") or _item_unread(item, "date"):
        return None
    return as_date(item["date"])


#: The dates that place an item's start and its end.
_DATE_OF = {"start": ("date",), "end": ("date", "end_date")}


def _moments_unread(item: Mapping, *moments: str) -> dict[str, str]:
    """Why the item's ``start`` or ``end`` cannot be placed (one that is not written, or has
    no date, is no matter)."""
    keys = [
        k
        for m in moments
        if item.get(m) and any(item.get(d) for d in _DATE_OF[m])
        for k in (*_DATE_OF[m], m)
    ]
    return _item_unread(item, *keys)


def _when(item: Mapping, which: str) -> dt.datetime | None:
    """The item's start or end as a naive local datetime, or None (absent or unreadable)."""
    date = item.get("end_date" if which == "end" else "date") or item.get("date")
    t = item.get(which)
    if not date or not t or _moments_unread(item, which):
        return None
    m = as_minutes(t)
    return dt.datetime.combine(as_date(date), dt.time()) + dt.timedelta(minutes=m)


def _sorted(items: Iterable[Mapping]) -> list[Mapping]:
    def key(item):
        when = _when(item, "start")
        return (_day(item) or dt.date.max,
                when or dt.datetime.max)  # fmt: skip

    return sorted(items, key=key)


# --------------------------------------------------------------------------- checks


def check_within_trip(it: Itinerary, *, severity: str = ERROR) -> list[Finding]:
    """Every dated item falls on one of the trip's days."""
    out = []
    if not (it.get("start") and it.get("end")):
        out.append(Finding("within-trip", "itinerary", UNKNOWN, WARNING,
                           "the itinerary has no start or end date"))  # fmt: skip
    elif why := _unread(it, _TRIP_FIELDS):
        out.append(_not_checked("within-trip", "itinerary", why))
    judged = not out
    for item in _items(it):
        for key in ("date", "end_date"):
            if why := _item_unread(item, key):
                out.append(_not_checked("within-trip", _subject(item), why))
            elif judged and item.get(key):
                out.append(within_trip(item[key], it["start"], it["end"],
                                       subject=_subject(item), severity=severity))  # fmt: skip
    return out


def check_plausible_dates(
    it: Itinerary,
    *,
    ref=None,
    max_past: dt.timedelta | None = DFLT_MAX_PAST,
    max_future: dt.timedelta | None = DFLT_MAX_FUTURE,
) -> list[Finding]:
    """The trip's own dates are not typos (a wrong year, a wrong century)."""
    unread = _unread(it, _TRIP_FIELDS)
    return [
        _not_checked("plausible-date", f"trip {k}", {k: unread[k]}, of="itinerary")
        if k in unread
        else plausible_date(
            it[k],
            ref=ref,
            subject=f"trip {k}",
            max_past=max_past,
            max_future=max_future,
        )  # fmt: skip
        for k in ("start", "end")
        if it.get(k)
    ]


def check_order(it: Itinerary, *, severity: str = ERROR) -> list[Finding]:
    """Each item ends after it starts, and timed items of a day do not overlap."""
    items = _sorted(_items(it))
    out = [
        _not_checked("order", _subject(i), why)
        for i in items
        if i.get("start") and (why := _moments_unread(i, "start", "end"))
    ]
    timed = [i for i in items if _when(i, "start")]
    for item in timed:
        start, end = _when(item, "start"), _when(item, "end")
        if end is not None and end < start:
            out.append(Finding("order", _subject(item), VIOLATED, severity,
                               f"ends ({end:%Y-%m-%d %H:%M}) before it starts "
                               f"({start:%Y-%m-%d %H:%M}); an overnight item needs end_date",
                               evidence={"start": str(start), "end": str(end)}))  # fmt: skip
    for prev, nxt in zip(timed, timed[1:]):
        p_end, n_start = _when(prev, "end"), _when(nxt, "start")
        if p_end is not None and n_start < p_end:
            overlap = int((p_end - n_start).total_seconds() // 60)
            out.append(Finding("order", _subject(nxt), VIOLATED, severity,
                               f"starts {overlap} minutes before {_subject(prev)} ends",
                               -overlap, "minutes",
                               {"previous": prev.get("id"), "next": nxt.get("id")}))  # fmt: skip
    return out


def check_times(
    it: Itinerary,
    *,
    windows: Mapping[str, str] = DFLT_WINDOWS,
    exempt_categories=DFLT_EXEMPT_CATEGORIES,
) -> list[Finding]:
    """Each item's start time is plausible for its category (no museum at 02:00)."""
    return [
        _not_checked("plausible-time", _subject(item), why)
        if (why := _item_unread(item, "start", "category"))
        else plausible_time(
            item["start"],
            _category(item),
            windows=windows,
            subject=_subject(item),
        )  # fmt: skip
        for item in _items(it)
        if item.get("start")
        and item.get("category")
        and not _exempt(item, exempt_categories)
    ]


def check_opening_hours(
    it: Itinerary,
    *,
    hours_parser: Callable | None = None,
    closed_on: Callable[[dt.date], bool] | None = None,
    default_visit_min: int = 60,
    exempt_categories=DFLT_EXEMPT_CATEGORIES,
) -> list[Finding]:
    """Each item with known opening hours is visited while the place is open."""
    out = []
    kw = {"closed_on": closed_on}
    if hours_parser is not None:
        kw["parser"] = hours_parser
    for item in _items(it):
        hours = item.get("opening_hours")
        if not (hours and item.get("start") and item.get("date")) or _exempt(
            item, exempt_categories
        ):
            continue
        why = _moments_unread(item, "start", "end") | _item_unread(item, "category")
        if hours_parser is None:  # another parser may read another shape
            why |= _item_unread(item, "opening_hours")
        if why:
            out.append(_not_checked("open-during", _subject(item), why))
            continue
        start = _when(item, "start")
        end = _when(item, "end") or start + dt.timedelta(minutes=default_visit_min)
        out.append(open_during(start, end, hours,
                               subject=_subject(item), **kw))  # fmt: skip
    return out


def check_place_vs_base(
    it: Itinerary,
    *,
    max_km: float = DFLT_MAX_DAY_RADIUS_KM,
    exempt_categories=DFLT_EXEMPT_CATEGORIES,
    transit_categories=DFLT_TRANSIT_CATEGORIES,
    severity: str = ERROR,
) -> list[Finding]:
    """Each activity is near where the itinerary has the traveller that day.

    Compares an item's place with its day's ``base`` (by distance when both have
    coordinates, by ``region`` when both name one). Transit items are skipped, and so is a
    day with transit on it (the traveller is moving, so two regions are expected).
    """
    days = it.get("days") or {}
    items = _items(it)
    unread = {id(i): _item_unread(i, "date", "category") for i in items}

    def moves(item) -> bool:  # one whose category cannot be read may
        return _category(item) in transit_categories or "category" in unread[id(item)]

    moving_days = {str(_day(i)) for i in items if _day(i) and moves(i)}
    # one that moves on a day that cannot be read may do so on any day
    maybe_moving = any("date" in unread[id(i)] and moves(i) for i in items)
    out = []
    for item in items:
        if _exempt(item, exempt_categories):
            continue
        subject, why = _subject(item), unread[id(item)]
        if why and (item.get("place") or moves(item)):
            out.append(_not_checked("place-vs-base", subject, why))
            continue
        if not (item.get("date") and item.get("place")) or moves(item):
            continue
        day = str(_day(item))
        if days.get(day) and not isinstance(days[day], Mapping):
            why = {"day": f"day {days[day]!r} is not a mapping with a base"}
            out.append(_not_checked("place-vs-base", subject, why, of=f"day {day}"))
            continue
        base = _part(days.get(day), "base")
        if not base:
            continue
        place = item["place"]
        ev = {"date": day, "base": _part(base, "name"), "place": _part(place, "name")}
        place_name = ev["place"] or "the place"
        if has_coordinates(place) and has_coordinates(base):
            km = haversine_km(place, base)
            ev["km"] = round(km, 1)
            if km > max_km:
                sev = WARNING if maybe_moving or day in moving_days else severity
                out.append(Finding("place-vs-base", subject, VIOLATED, sev,
                                   f"{place_name} is {km:.0f} km from "
                                   f"{ev['base'] or 'the day base'}, where the traveller "
                                   f"is on {day}", max_km - km, "km", ev))  # fmt: skip
            else:
                out.append(Finding("place-vs-base", subject, MET, severity, "",
                                   max_km - km, "km", ev))  # fmt: skip
        elif _part(place, "region") and _part(base, "region"):
            region, home = str(place["region"]), str(base["region"])
            same = region.strip().lower() == home.strip().lower()
            sev = WARNING if maybe_moving or day in moving_days else severity
            out.append(Finding("place-vs-base", subject, MET if same else VIOLATED, sev,
                               "" if same else f"{place_name} is in "
                               f"{region}, but the traveller is in {home} "
                               f"on {day}", evidence=ev))  # fmt: skip
        else:
            out.append(Finding("place-vs-base", subject, UNKNOWN, WARNING,
                               "no coordinates or region to compare", evidence=ev))  # fmt: skip
    return out


def _mode_unread(mode, modes) -> dict[str, str]:
    """Why there is no speed for ``mode``, by field name (empty when there is one)."""
    try:
        mode_of(mode, modes=modes)
    except (KeyError, AttributeError):  # an unknown name, or no name at all
        return {"mode": f"no speed is known for mode {mode!r}: pass modes= or router="}
    return {}


def check_legs(
    it: Itinerary,
    *,
    router: Callable | None = None,
    modes=DFLT_MODES,
    walk_km: float = DFLT_WALK_KM,
    exempt_categories=DFLT_EXEMPT_CATEGORIES,
    severity: str = ERROR,
) -> list[Finding]:
    """Consecutive timed items leave enough time to travel between them by the stated mode.

    Violated when even the optimistic estimate does not fit the gap; a warning when only the
    typical one does not. The mode is the next item's ``mode``; without one, legs shorter
    than ``walk_km`` are walked and longer ones driven (and the finding says it assumed). A
    leg is ``unknown`` when ``modes`` has no speed for its mode (a ``router`` gets any mode),
    or when an item whose time cannot be read may stand between its two ends (one whose date
    cannot be read may stand on any leg).
    """
    route = router or (lambda a, b, mode: estimate_minutes(a, b, mode, modes=modes))
    placed = [
        i for i in _sorted(_items(it))
        if i.get("place") and has_coordinates(i["place"])
        and not _exempt(i, exempt_categories)
    ]  # fmt: skip

    def unread(item) -> dict[str, str]:
        if not (item.get("date") and item.get("start")):
            return {}  # it has no moment, so it is on no leg
        return _moments_unread(item, "start") | _item_unread(item, "category")

    lost = [i for i in placed if unread(i)]
    out = [_not_checked("leg-feasible", _subject(i), unread(i)) for i in lost]
    timed = [i for i in placed if _when(i, "start") and not unread(i)]

    def may_stand_between(item, prev, nxt) -> bool:
        day = _day(item)  # without one it may be on any day, wherever it is listed
        return day is None or _day(prev) <= day <= _day(nxt)

    for prev, nxt in zip(timed, timed[1:]):
        subject = f"leg {prev.get('id', '?')} -> {nxt.get('id', '?')}"
        unread_end = [prev] if _moments_unread(prev, "end") else []
        between = [i for i in lost if may_stand_between(i, prev, nxt)]
        if first := next(iter(unread_end + between), None):
            why = unread(first) | _moments_unread(first, "end")
            out.append(_not_checked("leg-feasible", subject, why, of=_subject(first)))
            continue
        leave = _when(prev, "end") or _when(prev, "start")
        gap = (_when(nxt, "start") - leave).total_seconds() / 60
        crow_km = haversine_km(prev["place"], nxt["place"])
        mode = nxt.get("mode") or ("walk" if crow_km < walk_km else "car")
        if router is None and (why := _mode_unread(mode, modes)):
            out.append(_not_checked("leg-feasible", subject, why, of=_subject(nxt)))
            continue
        est = route(prev["place"], nxt["place"], mode)
        km = est.get("km", crow_km)  # a router's route length when it gives one
        ev = {"mode": mode, "km": round(km, 1), "gap_min": round(gap),
              "optimistic_min": round(est["optimistic"]), "typical_min": round(est["typical"]),
              "mode_assumed": not nxt.get("mode")}  # fmt: skip
        if gap < est["optimistic"]:
            out.append(Finding("leg-feasible", subject, VIOLATED, severity,
                               f"{round(gap)} min to cover {km:.0f} km by {mode}; even a fast "
                               f"{mode} needs about {round(est['optimistic'])} min",
                               gap - est["optimistic"], "minutes", ev))  # fmt: skip
        elif gap < est["typical"]:
            out.append(Finding("leg-feasible", subject, VIOLATED, WARNING,
                               f"{round(gap)} min to cover {km:.0f} km by {mode}; a typical "
                               f"{mode} needs about {round(est['typical'])} min",
                               gap - est["typical"], "minutes", ev))  # fmt: skip
        else:
            out.append(Finding("leg-feasible", subject, MET, severity, "",
                               gap - est["typical"], "minutes", ev))  # fmt: skip
    return out


#: The checks :func:`validate` runs by default, by name for the CLI.
DFLT_CHECKS: tuple[Callable[..., list[Finding]], ...] = (
    check_within_trip,
    check_plausible_dates,
    check_order,
    check_times,
    check_opening_hours,
    check_place_vs_base,
    check_legs,
)


def validate(
    it: Itinerary,
    *,
    checks: Iterable[Callable[..., list[Finding]]] = DFLT_CHECKS,
    **params,
) -> list[Finding]:
    """Run ``checks`` over itinerary ``it``; each check receives the ``params`` it names.

    A parameter that no selected check takes raises ``TypeError`` (a typo never passes
    silently). A parameter several checks name (``severity``, ``exempt_categories``) goes to
    each of them. A field that one of ``checks`` needed and could not read comes first,
    once, as a violation of ``fields``.

    >>> it = {"start": "2028-10-06", "end": "2028-10-08", "items": [
    ...     {"id": "1", "date": "2028-10-07", "start": "02:00", "category": "museum"},
    ...     {"id": "2", "date": "2028-10-10", "start": "10:00", "category": "museum"}]}
    >>> [(f.check, f.subject) for f in validate(it, ref="2026-12-19") if not f.ok]
    [('within-trip', 'item 2'), ('plausible-time', 'item 1')]
    """
    checks = list(checks)
    accepted = {c: inspect.signature(c).parameters for c in checks}
    unused = set(params) - {k for ps in accepted.values() for k in ps}
    if unused:
        raise TypeError(
            f"no selected check takes {sorted(unused)}; "
            f"checks: {[c.__name__ for c in checks]}"
        )
    out: list[Finding] = []
    for check in checks:
        kw = {k: v for k, v in params.items() if k in accepted[check]}
        out.extend(check(it, **kw))
    return [*_fields_unread(out), *out]

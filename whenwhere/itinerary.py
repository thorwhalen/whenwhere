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
from whenwhere.geo import DFLT_MODES, estimate_minutes, has_coordinates, haversine_km
from whenwhere.hours import DFLT_WINDOWS, as_minutes, open_during, plausible_time

#: Categories that mark a moment rather than an activity: no time or place checks.
DFLT_EXEMPT_CATEGORIES = frozenset({"marker", "comment", "note"})
#: Categories that move the traveller: they may be far from the day's base.
DFLT_TRANSIT_CATEGORIES = frozenset(
    {"transfer", "flight", "train", "ferry", "bus", "car", "drive", "transit"}
)
#: How far from the day's base an activity may be before it looks like the wrong day.
DFLT_MAX_DAY_RADIUS_KM = 120.0
#: Below this distance a leg with no stated mode is assumed walked; above, driven.
DFLT_WALK_KM = 1.5

Itinerary = Mapping


def _items(it: Itinerary) -> list[Mapping]:
    return list(it.get("items") or [])


def _subject(item: Mapping) -> str:
    title = item.get("title")
    return f"item {item.get('id', '?')}" + (f" ({title})" if title else "")


def _exempt(item: Mapping, exempt_categories) -> bool:
    return (item.get("category") or "").lower() in exempt_categories


def _when(item: Mapping, which: str) -> dt.datetime | None:
    """The item's start or end as a naive local datetime, or None."""
    date = item.get("end_date" if which == "end" else "date") or item.get("date")
    t = item.get(which)
    if not date or not t:
        return None
    m = as_minutes(t)
    return dt.datetime.combine(as_date(date), dt.time()) + dt.timedelta(minutes=m)


def _sorted(items: Iterable[Mapping]) -> list[Mapping]:
    def key(item):
        when = _when(item, "start")
        return (as_date(item["date"]) if item.get("date") else dt.date.max,
                when or dt.datetime.max)  # fmt: skip

    return sorted(items, key=key)


# --------------------------------------------------------------------------- checks


def check_within_trip(it: Itinerary, *, severity: str = ERROR) -> list[Finding]:
    """Every dated item falls on one of the trip's days."""
    if not (it.get("start") and it.get("end")):
        return [Finding("within-trip", "itinerary", UNKNOWN, WARNING,
                        "the itinerary has no start or end date")]  # fmt: skip
    out = []
    for item in _items(it):
        for key in ("date", "end_date"):
            if item.get(key):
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
    return [
        plausible_date(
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
    out = []
    timed = [i for i in _sorted(_items(it)) if _when(i, "start")]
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
        plausible_time(
            item["start"],
            item["category"].lower(),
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
        start = _when(item, "start")
        if not (item.get("opening_hours") and start) or _exempt(
            item, exempt_categories
        ):
            continue
        end = _when(item, "end") or start + dt.timedelta(minutes=default_visit_min)
        out.append(open_during(start, end, item["opening_hours"],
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
    moving_days = {
        str(as_date(i["date"])) for i in items
        if i.get("date") and (i.get("category") or "").lower() in transit_categories
    }  # fmt: skip
    out = []
    for item in items:
        cat = (item.get("category") or "").lower()
        if not (item.get("date") and item.get("place")) or _exempt(
            item, exempt_categories
        ):
            continue
        if cat in transit_categories:
            continue
        day = str(as_date(item["date"]))
        base = (days.get(day) or {}).get("base")
        subject = _subject(item)
        if not base:
            continue
        place = item["place"]
        ev = {"date": day, "base": base.get("name"), "place": place.get("name")}
        if has_coordinates(place) and has_coordinates(base):
            km = haversine_km(place, base)
            ev["km"] = round(km, 1)
            if km > max_km:
                sev = WARNING if day in moving_days else severity
                out.append(Finding("place-vs-base", subject, VIOLATED, sev,
                                   f"{place.get('name', 'the place')} is {km:.0f} km from "
                                   f"{base.get('name', 'the day base')}, where the traveller "
                                   f"is on {day}", max_km - km, "km", ev))  # fmt: skip
            else:
                out.append(Finding("place-vs-base", subject, MET, severity, "",
                                   max_km - km, "km", ev))  # fmt: skip
        elif place.get("region") and base.get("region"):
            same = place["region"].strip().lower() == base["region"].strip().lower()
            sev = WARNING if day in moving_days else severity
            out.append(Finding("place-vs-base", subject, MET if same else VIOLATED, sev,
                               "" if same else f"{place.get('name', 'the place')} is in "
                               f"{place['region']}, but the traveller is in {base['region']} "
                               f"on {day}", evidence=ev))  # fmt: skip
        else:
            out.append(Finding("place-vs-base", subject, UNKNOWN, WARNING,
                               "no coordinates or region to compare", evidence=ev))  # fmt: skip
    return out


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
    than ``walk_km`` are walked and longer ones driven (and the finding says it assumed).
    """
    route = router or (lambda a, b, mode: estimate_minutes(a, b, mode, modes=modes))
    timed = [
        i for i in _sorted(_items(it))
        if _when(i, "start") and i.get("place") and has_coordinates(i["place"])
        and not _exempt(i, exempt_categories)
    ]  # fmt: skip
    out = []
    for prev, nxt in zip(timed, timed[1:]):
        leave = _when(prev, "end") or _when(prev, "start")
        gap = (_when(nxt, "start") - leave).total_seconds() / 60
        crow_km = haversine_km(prev["place"], nxt["place"])
        mode = nxt.get("mode") or ("walk" if crow_km < walk_km else "car")
        est = route(prev["place"], nxt["place"], mode)
        km = est.get("km", crow_km)  # a router's route length when it gives one
        subject = f"leg {prev.get('id', '?')} -> {nxt.get('id', '?')}"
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
    each of them.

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
    return out

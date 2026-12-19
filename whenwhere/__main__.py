# SPDX-License-Identifier: MIT
"""Command line: ``whenwhere validate trip.json``, ``whenwhere distance``, ``whenwhere travel-time``,
``whenwhere open``, ``whenwhere heading``.

Every command prints JSON when given ``--json`` (for agents) and a short text otherwise.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys

from whenwhere import (
    day_heading,
    estimate_minutes,
    haversine_km,
    open_at,
    plausible_time,
    problems,
    validate,
)


def _place(text: str) -> tuple[float, float]:
    lat, lon = (float(x) for x in text.split(","))
    return lat, lon


def _emit(obj, as_json: bool, text: str) -> None:
    print(json.dumps(obj, indent=2, default=str) if as_json else text)


def _cmd_validate(a) -> int:
    with open(a.file) if a.file != "-" else sys.stdin as f:
        trip = json.load(f)
    params = {"ref": a.ref} if a.ref else {}
    findings = validate(trip, **params)
    shown = findings if a.all else problems(findings, include_unknown=a.unknown)
    text = (
        "\n".join(
            f"{f.outcome:8} {f.severity:7} {f.check:15} {f.subject}: {f.message}"
            for f in shown
        )
        or "no problems found"
    )
    _emit([f.to_dict() for f in shown], a.json, text)
    return (
        1
        if any(f.outcome == "violated" and f.severity == "error" for f in findings)
        else 0
    )


def _cmd_distance(a) -> int:
    km = haversine_km(_place(a.a), _place(a.b))
    _emit({"km": km}, a.json, f"{km:.1f} km (great circle)")
    return 0


def _cmd_travel_time(a) -> int:
    est = estimate_minutes(_place(a.a), _place(a.b), a.mode)
    _emit({**est, "mode": a.mode}, a.json,
          f"{a.mode}: {est['km']:.0f} km, about {est['typical']:.0f} min "
          f"(fast case {est['optimistic']:.0f} min; an estimate, not a timetable)")  # fmt: skip
    return 0


def _cmd_open(a) -> int:
    f = open_at(dt.datetime.fromisoformat(a.when), a.hours)
    _emit(f.to_dict(), a.json, f"{f.outcome}: {f.message or 'open'}")
    return 0 if f.outcome != "violated" else 1


def _cmd_time(a) -> int:
    f = plausible_time(a.time, a.category)
    _emit(f.to_dict(), a.json, f"{f.outcome}: {f.message or 'plausible'}")
    return 0 if f.outcome != "violated" else 1


def _cmd_heading(a) -> int:
    h = day_heading(a.text)
    _emit(h, a.json, "not a day heading" if h is None else json.dumps(h))
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="whenwhere", description=__doc__.split("\n")[0])
    p.add_argument("--json", action="store_true", help="print JSON")
    sub = p.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate", help="check an itinerary JSON file ('-' for stdin)")
    v.add_argument("file")
    v.add_argument("--ref", help="reference date for plausibility (default: today)")
    v.add_argument("--all", action="store_true", help="show met findings too")
    v.add_argument(
        "--unknown", action="store_true", help="also show what could not be checked"
    )
    v.set_defaults(func=_cmd_validate)
    d = sub.add_parser("distance", help="great-circle km between LAT,LON and LAT,LON")
    d.add_argument("a"), d.add_argument("b")
    d.set_defaults(func=_cmd_distance)
    t = sub.add_parser(
        "travel-time", help="estimated minutes between two places by mode"
    )
    t.add_argument("a"), t.add_argument("b")
    t.add_argument("--mode", default="car")
    t.set_defaults(func=_cmd_travel_time)
    o = sub.add_parser(
        "open", help="is a place with OSM opening hours open at a local time"
    )
    o.add_argument("hours"), o.add_argument("when", help="ISO local datetime")
    o.set_defaults(func=_cmd_open)
    tm = sub.add_parser(
        "time", help="is a local time plausible for an activity category"
    )
    tm.add_argument("time"), tm.add_argument("category")
    tm.set_defaults(func=_cmd_time)
    h = sub.add_parser(
        "heading", help="read a day heading ('Day 3', 'Tuesday, 14 March')"
    )
    h.add_argument("text")
    h.set_defaults(func=_cmd_heading)
    for s in (v, d, t, o, tm, h):
        s.add_argument("--json", action="store_true", help="print JSON")
    a = p.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    raise SystemExit(main())

# SPDX-License-Identifier: MIT
"""Command line: ``whenwhere validate trip.json``, ``whenwhere distance``, ``whenwhere travel-time``,
``whenwhere open``, ``whenwhere heading``.

Every command prints JSON when given ``--json`` (for agents) and a short text otherwise.
"""

from __future__ import annotations

import argparse
import datetime as dt
import inspect
import json
import os
import sys

from whenwhere import (
    DFLT_CHECKS,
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
    params = _load_params(a.params)
    from whenwhere.plan import PLAN_CHECKS

    every = (*DFLT_CHECKS, *PLAN_CHECKS)
    checks = every if (a.plan or a.source) else DFLT_CHECKS
    if a.source:
        params["source"] = _read_text(a.source)
    if a.locale:
        params["locale"] = a.locale
    if a.checks:
        by_name = {c.__name__.removeprefix("check_"): c for c in every}
        names = [n.strip().removeprefix("check_") for n in a.checks.split(",")]
        unknown = [n for n in names if n not in by_name]
        if unknown:
            raise ValueError(f"unknown checks {unknown}; known: {sorted(by_name)}")
        checks = [by_name[n] for n in names]
    if a.ref and any("ref" in inspect.signature(c).parameters for c in checks):
        params["ref"] = a.ref
    findings = validate(trip, checks=checks, **params)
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


def _read_text(arg: str) -> str:
    """A file's text, stdin for '-', else the argument itself."""
    if arg == "-":
        return sys.stdin.read()
    if len(arg) < 4096 and os.path.isfile(arg):
        with open(arg) as f:
            return f.read()
    return arg


def _cmd_dates(a) -> int:
    from whenwhere.mentions import find_dates

    ms = find_dates(_read_text(a.text), start=a.start, end=a.end, locale=a.locale,
                    min_confidence="high" if a.high else "low")  # fmt: skip
    text = (
        "\n".join(
            f"{m['kind']:8} {m['confidence']:4} {m['text']!r}: {m['date'] or '-'} ({m['basis']})"
            for m in ms
        )
        or "no date mentions"
    )
    _emit(ms, a.json, text)
    return 0


def _load_params(text: str | None) -> dict:
    """Check parameters from inline JSON or a JSON file; durations in days become timedeltas."""
    if not text:
        return {}
    if text.lstrip().startswith("{"):
        params = json.loads(text)
    else:
        with open(text) as f:
            params = json.load(f)
    for key in ("max_past", "max_future"):
        if isinstance(params.get(key), (int, float)):
            params[key] = dt.timedelta(days=params[key])
    return params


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
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", help="print JSON (for agents)")
    p = argparse.ArgumentParser(
        prog="whenwhere", description=__doc__.split("\n")[0], parents=[common]
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    def cmd(name, func, help):
        s = sub.add_parser(name, help=help, parents=[common])
        s.set_defaults(func=func)
        return s

    v = cmd("validate", _cmd_validate, "check an itinerary JSON file ('-' for stdin)")
    v.add_argument("file")
    v.add_argument("--ref", help="reference date for plausibility (default: today)")
    v.add_argument(
        "--plan",
        action="store_true",
        help="add the plan-level checks (dated, placed, day coverage)",
    )
    v.add_argument(
        "--source",
        help="the text the plan was read from (file, '-', or text): "
        "dates it mentions that no item carries are reported (implies --plan)",
    )
    v.add_argument("--locale", help="the source writer's locale, e.g. en-US, fr-FR")
    v.add_argument("--params", help="check parameters as JSON or a JSON file")
    v.add_argument("--checks", help="comma-separated check names (default: all)")
    v.add_argument("--all", action="store_true", help="show met findings too")
    v.add_argument(
        "--unknown", action="store_true", help="also show what could not be checked"
    )
    d = cmd("distance", _cmd_distance, "great-circle km between LAT,LON and LAT,LON")
    d.add_argument("a"), d.add_argument("b")
    t = cmd("travel-time", _cmd_travel_time, "estimated minutes between two places")
    t.add_argument("a"), t.add_argument("b")
    t.add_argument("--mode", default="car")
    o = cmd("open", _cmd_open, "is a place with OSM opening hours open at a local time")
    o.add_argument("hours"), o.add_argument("when", help="ISO local datetime")
    tm = cmd("time", _cmd_time, "is a local time plausible for an activity category")
    tm.add_argument("time"), tm.add_argument("category")
    dd = cmd(
        "dates", _cmd_dates, "list the date mentions in a text (file, '-', or text)"
    )
    dd.add_argument("text")
    dd.add_argument("--start"), dd.add_argument("--end"), dd.add_argument("--locale")
    dd.add_argument("--high", action="store_true", help="drop low-confidence mentions")
    h = cmd(
        "heading", _cmd_heading, "read a day heading ('Day 3', 'Tuesday, 14 March')"
    )
    h.add_argument("text")

    argv = sys.argv[1:] if argv is None else list(argv)
    a = p.parse_args(argv)
    a.json = a.json or "--json" in argv  # the flag works before or after the command
    try:
        return a.func(a)
    except (ValueError, KeyError, TypeError, OSError) as e:
        msg = str(e.args[0]) if isinstance(e, KeyError) and e.args else str(e)
        if a.json:
            print(json.dumps({"error": msg, "kind": type(e).__name__}))
        else:
            print(f"whenwhere: {msg}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

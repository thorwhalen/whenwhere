# SPDX-License-Identifier: MIT
"""Whole-itinerary checks on an invented trip (two cities about 400 km apart)."""

import datetime as dt
import json
import subprocess
import sys

import pytest

from whenwhere import Finding, problems, validate
from whenwhere.itinerary import check_legs, check_place_vs_base

# Invented places: a "North" city and a "South" city ~400 km apart, a museum in each.
NORTH = {"name": "North", "lat": -29.90, "lon": -71.25, "region": "North"}
SOUTH = {"name": "South", "lat": -33.45, "lon": -70.67, "region": "South"}  # ~400 km
NORTH_MUSEUM = {"name": "North museum", "lat": -29.91, "lon": -71.25, "region": "North"}
SOUTH_MUSEUM = {"name": "South museum", "lat": -33.44, "lon": -70.65, "region": "South"}


def trip(**over):
    base = {
        "start": "2028-10-06",
        "end": "2028-10-09",
        "days": {
            "2028-10-06": {"base": NORTH},
            "2028-10-07": {"base": NORTH},
            "2028-10-08": {"base": SOUTH},
            "2028-10-09": {"base": SOUTH},
        },
        "items": [
            {
                "id": "1",
                "date": "2028-10-07",
                "start": "10:00",
                "end": "12:00",
                "title": "Museum",
                "category": "museum",
                "place": NORTH_MUSEUM,
                "opening_hours": "Tu-Su 10:00-18:00",
            },
            {
                "id": "2",
                "date": "2028-10-08",
                "start": "09:00",
                "end": "11:00",
                "title": "Train south",
                "category": "train",
                "place": SOUTH,
                "mode": "train",
            },
            {
                "id": "3",
                "date": "2028-10-08",
                "start": "14:00",
                "end": "16:00",
                "title": "Museum",
                "category": "museum",
                "place": SOUTH_MUSEUM,
                "mode": "walk",
            },
        ],
    }
    base.update(over)
    return base


def bad(findings, check):
    return [f for f in problems(findings) if f.check == check]


def test_clean_trip_has_no_problems():
    assert problems(validate(trip(), ref="2026-12-19")) == []


def test_item_after_trip_end():
    t = trip()
    t["items"].append({"id": "9", "date": "2028-10-11", "title": "Late"})
    (f,) = bad(validate(t, ref="2026-12-19"), "within-trip")
    assert f.subject == "item 9 (Late)" and f.margin == -2


def test_museum_at_two_in_the_morning():
    t = trip()
    t["items"][0]["start"] = "02:00"
    t["items"][0]["end"] = "03:00"
    found = problems(validate(t, ref="2026-12-19"))
    assert {f.check for f in found} >= {"plausible-time", "open-during"}


def test_place_inconsistent_with_day_base():
    # the South museum on a day the traveller is based in North, no transit that day
    t = trip()
    t["items"][0]["place"] = SOUTH_MUSEUM
    (f,) = bad(check_place_vs_base(t), "place-vs-base")
    assert f.severity == "error" and f.evidence["km"] > 100


def test_transit_day_only_warns():
    t = trip()
    t["items"][2]["date"] = "2028-10-08"
    t["days"]["2028-10-08"] = {
        "base": NORTH
    }  # base says North, but a train runs that day
    (f,) = bad(check_place_vs_base(t), "place-vs-base")
    assert f.severity == "warning"


def test_region_comparison_without_coordinates():
    t = trip(days={"2028-10-07": {"base": {"name": "North", "region": "North"}}})
    t["items"] = [
        {
            "id": "1",
            "date": "2028-10-07",
            "category": "museum",
            "place": {"name": "Somewhere", "region": "South"},
        }
    ]
    (f,) = bad(check_place_vs_base(t), "place-vs-base")
    assert "South" in f.message


def test_infeasible_leg():
    t = trip()
    t["items"][1]["end"] = "11:00"
    t["items"].insert(
        1,
        {
            "id": "1b",
            "date": "2028-10-07",
            "start": "12:30",
            "category": "museum",
            "place": SOUTH_MUSEUM,
            "mode": "car",
        },
    )
    t["days"]["2028-10-07"]["base"] = NORTH
    legs = bad(check_legs(t), "leg-feasible")
    assert legs and legs[0].subject == "leg 1 -> 1b" and legs[0].severity == "error"


def test_leg_with_typical_shortfall_warns():
    t = trip()
    t["items"][2]["start"] = "11:20"  # 20 min after arriving, ~1 km walk is fine
    t["items"][2]["place"] = {"name": "Far side", "lat": -33.40, "lon": -70.67}
    t["items"][2]["mode"] = "walk"  # ~5.5 km walk in 20 min: impossible even fast
    legs = bad(check_legs(t), "leg-feasible")
    assert legs and legs[0].severity == "error"


def test_router_seam_is_used():
    calls = []

    def router(a, b, mode):
        calls.append(mode)
        return {"optimistic": 1, "typical": 2, "km": 0}

    check_legs(trip(), router=router)
    assert calls


def test_overnight_item_needs_end_date():
    t = trip()
    t["items"].append(
        {
            "id": "f",
            "date": "2028-10-06",
            "start": "22:00",
            "end": "07:00",
            "category": "flight",
        }
    )
    assert bad(validate(t, ref="2026-12-19"), "order")
    t["items"][-1]["end_date"] = "2028-10-07"
    assert not bad(validate(t, ref="2026-12-19"), "order")


def test_exempt_markers_skip_time_checks():
    t = trip()
    t["items"].append(
        {
            "id": "m",
            "date": "2028-10-07",
            "start": "04:00",
            "category": "note",
            "title": "Reminder",
        }
    )
    assert not bad(validate(t, ref="2026-12-19"), "plausible-time")


def test_custom_windows_and_checks():
    t = trip()
    found = validate(
        t,
        checks=[__import__("whenwhere").check_times],
        windows={"museum": "11:00-12:00"},
    )
    assert [f.subject for f in problems(found)] == [
        "item 1 (Museum)",
        "item 3 (Museum)",
    ]


def test_findings_are_json_ready():
    json.dumps([f.to_dict() for f in validate(trip(), ref="2026-12-19")])
    with pytest.raises(ValueError):
        Finding("x", "y", "maybe")


def test_cli_validate(tmp_path):
    t = trip()
    t["items"][0]["start"] = "02:00"
    p = tmp_path / "trip.json"
    p.write_text(json.dumps(t))
    r = subprocess.run(
        [
            sys.executable,
            "-m",
            "whenwhere",
            "validate",
            str(p),
            "--json",
            "--ref",
            "2026-12-19",
        ],
        capture_output=True,
        text=True,
    )
    out = json.loads(r.stdout)
    assert r.returncode == 1 and any(f["check"] == "open-during" for f in out)


def test_unknown_param_is_an_error():
    with pytest.raises(TypeError):
        validate(trip(), max_kms=10)


def test_router_km_is_reported():
    def router(a, b, mode):
        return {"optimistic": 1, "typical": 2, "km": 999}

    legs = check_legs(trip(), router=router)
    assert legs and all(f.evidence["km"] == 999 for f in legs)


def _cli(*args):
    r = subprocess.run(
        [sys.executable, "-m", "whenwhere", *args], capture_output=True, text=True
    )
    return r.returncode, r.stdout


def test_cli_json_flag_anywhere_and_errors(tmp_path):
    code, out = _cli("--json", "distance", "0,0", "0,1")
    assert code == 0 and "km" in json.loads(out)
    code, out = _cli("travel-time", "0,0", "0,1", "--mode", "teleport", "--json")
    assert code == 2 and "teleport" in json.loads(out)["error"]


def test_cli_params_and_checks(tmp_path):
    p = tmp_path / "trip.json"
    p.write_text(json.dumps(trip()))
    code, out = _cli(
        "validate",
        str(p),
        "--json",
        "--ref",
        "2026-12-19",
        "--checks",
        "times",
        "--params",
        '{"windows": {"museum": "11:00-12:00"}}',
    )
    assert code == 0 and {f["check"] for f in json.loads(out)} == {"plausible-time"}
    code, out = _cli("validate", str(p), "--json", "--params", '{"max_kms": 1}')
    assert code == 2

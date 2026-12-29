# SPDX-License-Identifier: MIT
"""One field that cannot be read costs its own item's checks, not the trip's (invented trip)."""

import copy
import json
import subprocess
import sys

import pytest

from whenwhere import (
    DFLT_CHECKS,
    DFLT_MODES,
    PLAN_CHECKS,
    Finding,
    check_legs,
    check_opening_hours,
    check_place_vs_base,
    validate,
    validate_plan,
)

REF = "2028-01-01"
TOWN = {"name": "Town", "lat": 10.0, "lon": 20.0, "region": "Coast"}
FORT = {"name": "Fort", "lat": 10.01, "lon": 20.0, "region": "Coast"}
FAR = {"name": "Lighthouse", "lat": 14.0, "lon": 20.0, "region": "Cape"}
TRIP = {
    "start": "2028-10-06",
    "end": "2028-10-08",
    "days": {d: {"base": TOWN} for d in ("2028-10-06", "2028-10-07", "2028-10-08")},
    "items": [
        {"id": "a", "date": "2028-10-06", "start": "10:00", "end": "11:00",
         "category": "museum", "place": TOWN, "opening_hours": "Mo-Su 09:00-18:00"},
        {"id": "b", "date": "2028-10-06", "start": "12:00", "end": "13:00",
         "category": "museum", "place": FORT, "opening_hours": "Mo-Su 09:00-18:00"},
        # wrong in four ways, whatever happens to the others: hour, hours, base, travel time
        {"id": "z", "date": "2028-10-07", "start": "03:00", "end": "04:00",
         "category": "museum", "place": FORT, "opening_hours": "Mo-Su 09:00-18:00"},
        {"id": "y", "date": "2028-10-07", "start": "05:00", "end": "06:00",
         "category": "sight", "place": FAR, "mode": "car"},
    ],
}  # fmt: skip


def trip(index=None, **fields):
    t = copy.deepcopy(TRIP)
    (t if index is None else t["items"][index]).update(fields)
    return t


def violated(findings):
    return {(f.check, f.subject) for f in findings if f.outcome == "violated"}


def unknown(findings):
    return {(f.check, f.subject) for f in findings if f.outcome == "unknown"}


OTHERS = {
    ("plausible-time", "item z"),
    ("plausible-time", "item y"),
    ("open-during", "item z"),
    ("place-vs-base", "item y"),
    ("leg-feasible", "leg z -> y"),
}


def test_the_trip_itself():
    found = validate(TRIP, ref=REF)
    assert violated(found) == OTHERS and unknown(found) == set()


@pytest.mark.parametrize(
    "field, value, needed_by, legs",
    [
        (
            "start",
            "9am",
            {"order", "plausible-time", "open-during", "leg-feasible"},
            {"leg b -> z"},  # "a" may stand anywhere on the day of "b"
        ),
        (
            "start",
            9,
            {"order", "plausible-time", "open-during", "leg-feasible"},
            {"leg b -> z"},
        ),
        ("end", "noon", {"order", "open-during"}, {"leg a -> b"}),
        (
            "end_date",
            "tomorrow",
            {"within-trip", "order", "open-during"},
            {"leg a -> b"},
        ),
        (
            "date",
            "7 Oct",
            {"within-trip", "order", "open-during", "leg-feasible", "place-vs-base"},
            set(),  # "a" stands before "b" in the list
        ),
    ],
)
def test_one_unreadable_field(field, value, needed_by, legs):
    found = validate(trip(0, **{field: value}), ref=REF)
    assert violated(found) == OTHERS | {("fields", "item a")}
    of_item = {check for check, subject in unknown(found) if subject == "item a"}
    assert of_item == needed_by
    assert unknown(found) - {(c, "item a") for c in needed_by} == {
        ("leg-feasible", leg) for leg in legs
    }
    (f,) = [f for f in found if f.check == "fields"]  # once, whatever needed it
    assert repr(value) in f.message and f.severity == "error"
    assert f.evidence == {"field": field}
    json.dumps([f.to_dict() for f in found])


CHECKS_THAT_READ = {
    "date": {"within_trip", "order", "opening_hours", "place_vs_base", "legs", "dated"}
    | {"day_coverage", "source_dates"},
    "end_date": {"within_trip", "order", "opening_hours"},
    "start": {"order", "times", "opening_hours", "legs"},
    "end": {"order", "opening_hours"},
    "mode": {"legs"},
    "category": {"times", "opening_hours", "place_vs_base", "legs", "placed"},
}


@pytest.mark.parametrize("check", [*DFLT_CHECKS, *PLAN_CHECKS])
@pytest.mark.parametrize("field", CHECKS_THAT_READ)
def test_each_check_alone_names_the_field_it_needed(check, field):
    name = check.__name__.removeprefix("check_")
    params = {"source": "6 October: fort"} if name == "source_dates" else {}
    value = ["museum"] if field == "category" else "??"
    t = trip(items=[trip(1, **{field: value})["items"][1]])
    if name == "legs":
        t["items"].insert(0, copy.deepcopy(TRIP["items"][0]))
    found = validate(t, checks=[check], **params)
    named = [f.subject for f in found if f.check == "fields"]
    assert named == (["item b"] if name in CHECKS_THAT_READ[field] else [])


def test_a_leg_is_not_judged_across_an_item_that_was_lost():
    a, b, c = (copy.deepcopy(TRIP["items"][i]) for i in range(3))
    b.update(place=FAR, start="1pm", end="14:00", mode="car")
    c.update(date=a["date"], place=FAR, start="16:00", end="17:00", mode="walk")
    for lost in ({}, {"date": "6 Oct"}):
        t = trip(items=[a, {**b, **lost}, c])
        legs = [f for f in check_legs(t) if f.subject == "leg a -> z"]
        assert [f.outcome for f in legs] == ["unknown"]
        assert "1pm" in legs[0].message
    t = trip(items=[a, c, {**b, "date": "6 Oct"}])  # last in the list: after both
    assert ("leg-feasible", "leg a -> z") in violated(check_legs(t))
    t = trip(items=[a, {**b, "date": "2028-10-08"}, c])  # another day
    assert ("leg-feasible", "leg a -> z") in violated(check_legs(t))


def test_the_place_in_the_list_says_when_only_in_a_list_in_order():
    a, b, c = (copy.deepcopy(TRIP["items"][i]) for i in range(3))
    b.update(date="6 Oct")
    c.update(date=a["date"], place=FAR, start="11:10", end="12:00")
    legs = lambda *items: check_legs(trip(items=[*items]))  # noqa: E731
    leg = ("leg-feasible", "leg a -> z")
    assert leg in unknown(legs(a, b, c))
    assert leg in violated(legs(a, c, b)) and leg in violated(legs(b, a, c))
    assert leg in unknown(legs(c, a, b))  # not in order: "b" may be anywhere


@pytest.mark.parametrize("plan", [False, True])
def test_a_bad_date_is_named_in_a_trip_without_dates(plan):
    items = [{"id": "m", "date": "7 Oct", "title": "Mill"}]
    found = (validate_plan if plan else validate)({"items": items})
    assert ("fields", "item m (Mill)") in violated(found)
    assert ("within-trip", "itinerary") in unknown(found)


def test_every_item_with_a_bad_date_is_named():
    t = trip(items=[{"id": "m", "date": "7 Oct"}, {"id": "n", "date": "8 Oct"}])
    for check in PLAN_CHECKS[2:]:
        found = validate(
            t, checks=[check], **({"source": "x"} if "source" in check.__name__ else {})
        )
        assert violated(found) == {("fields", "item m"), ("fields", "item n")}


def test_items_without_an_id_are_each_named():
    t = trip(items=[{"date": "2028-10-06", "start": s} for s in ("9am", "noon", "9am")])
    named = [f.message for f in validate(t, ref=REF) if f.check == "fields"]
    assert len(named) == 2 and "9am" in named[0] and "noon" in named[1]


def test_the_fields_come_first():
    found = validate(trip(3, start="9am"), ref=REF)
    assert [f.check for f in found].index("fields") == 0


@pytest.mark.parametrize("start", ["morning", "09:00"])
def test_a_time_without_a_date_is_no_fault_and_on_no_leg(start):
    t = trip()
    t["items"].insert(1, {"id": "u", "start": start, "place": FAR, "opening_hours": 5})
    found = validate(t, ref=REF)
    assert violated(found) == OTHERS and unknown(found) == set()


def test_an_end_without_a_start_is_not_needed_for_the_order():
    t = trip(0, end="noon")
    del t["items"][0]["start"]
    assert ("order", "item a") not in unknown(validate(t, ref=REF))


@pytest.mark.parametrize("evidence", [{"unread": 3}, {"unread": {"m1": "new"}}, None])
def test_a_callers_check_may_use_any_evidence(evidence):
    inbox = lambda it: [
        Finding("inbox", "m1", "unknown", "warning", "", evidence=evidence)
    ]  # noqa: E731
    assert [f.check for f in validate(TRIP, checks=[inbox])] == ["inbox"]


def test_no_day_is_called_empty_while_an_item_has_no_readable_date():
    found = validate_plan(trip(2, date="7 Oct"), ref=REF, source="8 October: fort")
    assert ("day-coverage", "2028-10-08") in unknown(found)
    assert ("source-dates", "8 October") in unknown(found)
    assert not {"day-coverage", "source-dates"} & {c for c, _ in violated(found)}
    assert ("dated", "item z") in unknown(found)


@pytest.mark.parametrize(
    "mover",
    [
        {"date": "7 Oct", "category": "train"},
        {"date": "7 Oct", "category": ["train"]},
        {"date": "2028-10-07", "category": ["train"]},
    ],
)
@pytest.mark.parametrize("by", ["km", "region"])
def test_an_item_that_may_move_the_traveller_that_day(mover, by):
    sight = copy.deepcopy(TRIP["items"][3])
    if by == "region":
        sight["place"] = {"name": "Lighthouse", "region": "Cape"}
    t = trip(items=[sight, {"id": "t", **mover}])
    found = validate(t, checks=[check_place_vs_base])
    severity = {f.subject: f.severity for f in found if f.outcome == "violated"}
    assert severity == {"item t": "error", "item y": "warning"}  # the field, the sight
    t["items"][1] = {"id": "t", "date": "2028-10-06", "category": "train"}
    (f,) = [f for f in validate(t, checks=[check_place_vs_base]) if not f.ok]
    assert (f.subject, f.severity) == ("item y", "error")


@pytest.mark.parametrize("field", ["start", "end"])
def test_unreadable_trip_dates(field):
    found = validate_plan(trip(**{field: "autumn"}), ref=REF, source="7 October: fort")
    assert violated(found) == OTHERS | {("fields", "itinerary")}
    assert unknown(found) == {
        ("within-trip", "itinerary"),
        ("plausible-date", f"trip {field}"),
        ("day-coverage", "itinerary"),
        ("source-dates", "itinerary"),
    }


@pytest.mark.parametrize("empty", ["", None])
def test_an_empty_trip_date_is_no_date(empty):
    found = validate_plan(trip(end=empty), ref=REF, source="7 October: fort")
    assert violated(found) == OTHERS


@pytest.mark.parametrize("mode", ["metro", "tram", " ", ["walk"]])
def test_a_mode_with_no_speed(mode):
    found = validate(trip(1, mode=mode), ref=REF)
    assert violated(found) == OTHERS | {("fields", "item b")}
    assert unknown(found) == {("leg-feasible", "leg a -> b")}


def test_a_mode_that_no_leg_needs_is_no_fault():
    assert violated(validate(trip(0, mode="metro"), ref=REF)) == OTHERS


def test_the_speeds_are_the_callers():
    tram = {**DFLT_MODES, "metro": DFLT_MODES["bus"]}
    assert unknown(validate(trip(1, mode="metro"), ref=REF, modes=tram)) == set()
    only = {"walk": DFLT_MODES["walk"]}
    found = validate(TRIP, checks=[check_legs], modes=only)
    assert ("fields", "item y") in violated(found)  # by car


def test_an_end_date_without_an_end_is_not_needed_for_the_leg():
    t = trip(0, end_date="tomorrow")
    del t["items"][0]["end"]
    assert unknown(check_legs(t)) == set()


def test_a_router_gets_every_mode():
    seen = []

    def router(a, b, mode):
        seen.append(mode)
        return {"optimistic": 1, "typical": 2}

    found = check_legs(trip(1, mode="metro"), router=router)
    assert "metro" in seen and unknown(found) == set()


@pytest.mark.parametrize(
    "fields",
    [{"place": "Fort"}, {"place": [10.01, 20.0]}, {"place": {"name": "Fort", "region": 7}}],
)  # fmt: skip
def test_a_field_of_another_shape(fields):
    assert (
        violated(validate(trip(0, **fields), ref=REF)) - {("place-vs-base", "item a")}
        == OTHERS
    )


def test_a_category_that_is_no_string():
    found = validate(trip(0, category=["museum"]), ref=REF)
    assert violated(found) == OTHERS | {("fields", "item a")}
    assert {c for c, s in unknown(found) if s == "item a"} == {
        "plausible-time",
        "open-during",
        "place-vs-base",
        "leg-feasible",
    }
    legs = {s for c, s in unknown(found) if c == "leg-feasible"}
    assert legs == {
        "item a",
        "leg b -> z",
    }  # "a" is no end of a leg, and may stand on one


def test_a_check_says_nothing_of_an_item_it_does_not_judge():
    t = trip(0, category=["museum"])
    del t["items"][0]["start"]
    assert unknown(check_legs(t)) == set()
    t = trip(0, date="7 Oct")
    del t["items"][0]["place"]
    assert unknown(check_place_vs_base(t)) == set()


def test_opening_hours_of_another_shape():
    t = trip(0, opening_hours={"mo": "9-18"})
    assert violated(validate(t, ref=REF)) == OTHERS | {("fields", "item a")}
    always = lambda spec: {d: [(0, 1440)] for d in range(7)}  # noqa: E731
    assert (
        violated(validate(t, checks=[check_opening_hours], hours_parser=always))
        == set()
    )


def test_a_day_of_another_shape():
    t = trip(days={"2028-10-07": "Town"})
    found = validate(t, ref=REF)
    assert ("fields", "day 2028-10-07") in violated(found)
    assert ("place-vs-base", "item y") in unknown(found)


def test_places_by_name_only():
    t = trip(0, place="Fort", date="2028-10-07")
    (f,) = [
        f
        for f in validate(t, ref=REF)
        if (f.check, f.subject) == ("place-vs-base", "item a")
    ]
    assert f.outcome == "unknown" and f.evidence["place"] == "Fort"
    assert not any(f.check == "fields" for f in validate(t, ref=REF))


def test_wrong_parameters_still_raise():
    with pytest.raises(ValueError):
        validate(TRIP, ref="next year")


def _cli(tmp_path, t, *args):
    p = tmp_path / "trip.json"
    p.write_text(json.dumps(t))
    cmd = [
        sys.executable,
        "-m",
        "whenwhere",
        "validate",
        str(p),
        "--ref",
        REF,
        "--json",
    ]
    return subprocess.run([*cmd, *args], capture_output=True, text=True)


@pytest.mark.parametrize("checks", [(), ("--checks", "legs")])
@pytest.mark.parametrize("field", [{}, {"mode": "metro"}, {"start": "9am"}])
def test_cli_never_passes_a_field_it_could_not_read(tmp_path, checks, field):
    r = _cli(tmp_path, trip(items=trip(1, **field)["items"][:2]), *checks)
    shown = [(f["check"], f["subject"]) for f in json.loads(r.stdout)]
    expected = [("fields", "item b")] if field else []
    assert (r.returncode, shown, r.stderr) == (len(expected), expected, "")

# SPDX-License-Identifier: MIT
"""An item that ends on a later day, and a day counted from something a line names."""

import pytest

from whenwhere import complete_dates, validate_plan


def outcomes(items, *, source=None, end="2028-05-11", **params):
    """``{(check, subject): outcome}`` of the two checks that look for missed days."""
    trip = {"start": "2028-05-06", "end": end, "items": items}
    fs = validate_plan(trip, source=source, ref="2028-01-01", **params)
    return {
        (f.check, f.subject.removeprefix("2028-05-")): f.outcome
        for f in fs
        if f.check in ("day-coverage", "source-dates")
    }


FLIGHT = {"id": "f", "category": "transfer", "date": "2028-05-06", "end_date": "2028-05-07"}


def test_an_overnight_item_is_on_both_its_days():
    found = outcomes([FLIGHT], source="Fly 6 May, land 7 May", end="2028-05-07")
    assert set(found.values()) == {"met"}


def test_the_days_inside_a_longer_item_are_unknown_not_missed():
    cruise = {"id": "c", "category": "cruise", "date": "2028-05-06", "end_date": "2028-05-09"}
    found = outcomes([cruise], source="8 May: snorkelling. 10 May: museum")
    assert [found["day-coverage", d] for d in ("06", "07", "08", "09", "10")] == [
        "met", "unknown", "unknown", "met", "violated",
    ]  # fmt: skip
    assert found["source-dates", "8 May"] == "unknown"
    assert found["source-dates", "10 May"] == "violated"


@pytest.mark.parametrize("category", ["hotel", "Lodging", "car rental"])
def test_a_stay_does_not_plan_the_days_between(category):
    stay = {"id": "h", "category": category, "date": "2028-05-06", "end_date": "2028-05-11"}
    found = outcomes([stay], source="8 May: snorkelling")
    assert found["day-coverage", "08"] == found["source-dates", "8 May"] == "violated"
    assert found["day-coverage", "11"] == "met"  # check-out
    assert outcomes([stay], stay_categories=())["day-coverage", "08"] == "unknown"


@pytest.mark.parametrize("end_date", ["2028-05-05", "soon", None, "9999-12-31"])
def test_an_odd_end_date_covers_no_day_of_its_own(end_date):
    found = outcomes([{"id": "x", "category": "hotel", "date": "2028-05-06", "end_date": end_date}])
    assert found["day-coverage", "06"] == "met"
    assert found["day-coverage", "07"] == "violated"


def test_a_category_that_is_no_text_stops_nothing():
    item = {"id": "x", "category": ["hotel"], "date": "2028-05-06", "end_date": "2028-05-09"}
    assert outcomes([item])["day-coverage", "08"] == "unknown"


def dated(when, *, heading=None, **params):
    draft = [{"id": "c", "text": "Concert", "date": "2028-05-07"},
             {"id": "m", "text": "Museum", "date": "2028-05-09"}]  # fmt: skip
    if heading:
        draft.append({"heading": heading})
    lines, _ = complete_dates([*draft, {"text": "Picnic", "when": when}],
                              start="2028-05-06", end="2028-05-12", **params)  # fmt: skip
    last = lines[-1]
    return last["date"], last["date_source"], last["date_confirmed"]


@pytest.mark.parametrize(
    "when",
    ["the day after the concert", "The day after Anna's recital", "the day after we land",
     "le lendemain du concert", "il giorno dopo il concerto", "il giorno dopo l'arrivo",
     "al día siguiente del concierto", "al día siguiente a la boda", "no dia seguinte ao concerto",
     "am Tag nach dem Konzert", "the day before the concert"],
)  # fmt: skip
@pytest.mark.parametrize("heading", [None, "Wed 10 May"])
def test_a_day_counted_from_something_named_waits_for_a_person(when, heading):
    date, source, confirmed = dated(when, heading=heading)
    assert (source, confirmed) == ("proposed", False)


def test_a_day_counted_from_something_named_goes_to_infer():
    def ask(line, so_far):
        return {"anchor": "concert", "offset_days": 1, "reason": line["when"]}

    assert dated("the day after the concert", infer=ask) == ("2028-05-08", "inferred", False)


@pytest.mark.parametrize(
    "when",
    ["the day after", "the day after, early", "The day after at 10", "the day after in the morning",
     "next day", "the following day after lunch", "le lendemain", "le lendemain à 10h",
     "il giorno dopo", "il giorno dopo alle 10", "al día siguiente a las 10", "no dia seguinte às 10",
     "am nächsten Tag"],
)  # fmt: skip
def test_the_next_day_follows_the_previous_item(when):
    assert dated(when) == ("2028-05-10", "relative", True)


def test_a_date_beside_the_phrase_is_read():
    assert dated("8 May, the day after the concert") == ("2028-05-08", "read", True)

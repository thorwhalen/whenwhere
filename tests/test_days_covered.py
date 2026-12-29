# SPDX-License-Identifier: MIT
"""An item that ends on a later day, and a day counted from something a line names."""

import time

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
        "met", "unknown", "unknown", "unknown", "violated",
    ]  # fmt: skip
    assert found["source-dates", "8 May"] == "unknown"
    assert found["source-dates", "10 May"] == "violated"


@pytest.mark.parametrize(
    "category", ["hotel", "Lodging", "car", "villa", "hôtel", "insurance", ["hotel"], None]
)
def test_a_booking_of_several_days_does_not_plan_them(category):
    stay = {"id": "h", "category": category, "date": "2028-05-06", "end_date": "2028-05-11"}
    source = "8 May: snorkelling. 11 May: fly home"
    found = outcomes([stay], source=source)
    assert found["day-coverage", "08"] == found["source-dates", "8 May"] == "violated"
    # the check-out is on it, but the flight home may be missed
    assert found["day-coverage", "11"] == found["source-dates", "11 May"] == "unknown"


@pytest.mark.parametrize("category", ["note", "marker", "comment"])
def test_a_note_of_several_days_is_on_its_first(category):
    note = {"id": "n", "category": category, "date": "2028-05-06", "end_date": "2028-05-11"}
    found = outcomes([note], source="11 May: fly home")
    assert found["day-coverage", "06"] == "met"
    assert found["day-coverage", "11"] == found["source-dates", "11 May"] == "violated"


def test_what_fills_its_days_can_be_named_and_is_shown_as_a_warning():
    course = {"id": "x", "category": "Course ", "date": "2028-05-06", "end_date": "2028-05-09"}
    trip = {"start": "2028-05-06", "end": "2028-05-09", "items": [course]}
    params = {"source": "8 May: lesson", "ref": "2028-01-01"}
    fs = validate_plan(trip, **params, spanning_categories=["course"])
    maybe = [f for f in fs if f.check in ("day-coverage", "source-dates") and f.outcome == "unknown"]
    assert [(f.subject, f.severity) for f in maybe] == [
        ("2028-05-07", "warning"), ("2028-05-08", "warning"),
        ("2028-05-09", "warning"), ("8 May", "warning"),
    ]  # fmt: skip
    assert "x (2028-05-06 to 2028-05-09)" in maybe[0].message and maybe[3].evidence


@pytest.mark.parametrize("category", ["cruise", "tour", "trek", "festival", "conference"])
def test_the_last_day_of_what_is_no_travel_is_asked_about(category):
    item = {"id": "c", "category": category, "date": "2028-05-06", "end_date": "2028-05-09"}
    found = outcomes([item], source="8 May: walk. 9 May: fly home")
    assert found["source-dates", "8 May"] == found["source-dates", "9 May"] == "unknown"


@pytest.mark.parametrize("end_date", ["2028-05-06", "soon", None])
def test_an_odd_end_date_covers_no_day_of_its_own(end_date):
    cruise = {"id": "x", "category": "cruise", "date": "2028-05-07", "end_date": end_date}
    found = outcomes([cruise])
    assert [found["day-coverage", d] for d in ("06", "07", "08")] == ["violated", "met", "violated"]


def dated(when, *, heading=None, **params):
    draft = [{"id": "c", "text": "Concert", "date": "2028-05-07"},
             {"id": "m", "text": "Museum", "date": "2028-05-09"}]  # fmt: skip
    if heading:
        draft.append({"heading": heading})
    lines, _ = complete_dates([*draft, {"text": "Picnic", "when": when}],
                              start="2028-05-06", end="2028-05-12", **params)  # fmt: skip
    last = lines[-1]
    return last["date"], last["date_source"], last["date_confirmed"]


@pytest.mark.parametrize("heading", [None, "Wed 10 May"])
@pytest.mark.parametrize(
    "when, date",
    [
        ("the day after the concert", "2028-05-08"),
        ("the following day after the concert at the opera", "2028-05-08"),
        ('The day after "Concert"', "2028-05-08"),
        ("le lendemain du concert", "2028-05-08"),
        ("le jour suivant le concert", "2028-05-08"),
        ("le surlendemain du concert", "2028-05-09"),
        ("la veille du concert", "2028-05-06"),
        ("the day before the concert", "2028-05-06"),
        ("the day after the concert on 7 May", "2028-05-08"),
        ("the day after the 10 May gala", "2028-05-11"),
        ("le lendemain du 10 mai", "2028-05-11"),
        ("am Folgetag des 10.05.2028", "2028-05-11"),
        ("the day after 10.05", "2028-05-11"),
        ("al día siguiente del 10 de mayo", "2028-05-11"),
        ("the day after the Wednesday gala", "2028-05-11"),
        ("Concert 7 May; the day after the concert", "2028-05-08"),
        ("Tuesday, the day after the concert", "2028-05-08"),
        ("the day after the dinner on 10 May", "2028-05-11"),
    ],
)
def test_a_day_counted_from_what_the_phrase_names(when, date, heading):
    assert dated(when, heading=heading) == (date, "inferred", False)


@pytest.mark.parametrize("heading", [None, "Tue 9 May"])
@pytest.mark.parametrize(
    "when",
    ["The day after Anna's recital", "the day after we land", "the day after 2 recitals",
     "il giorno dopo il ballo", "il giorno dopo l'arrivo", "il giorno seguente al ballo",
     "al día siguiente de la boda", "el día después del baile", "no dia seguinte ao baile",
     "am Tag nach dem Ball", "am Tag nach unserer Ankunft", "am Folgetag des Balls",
     "le lendemain des noces", "am nächsten Tag nach dem Ball",
     "the day after the evening gala", "the day after the dinner party", "the day after that gala",
     "le lendemain du dîner de gala", "le lendemain du petit bal", "il giorno dopo la cena di gala",
     "am nächsten Tag nach dem Abendball", "am nächsten Tag nach dem Frühlingsfest"],
)  # fmt: skip
def test_a_name_that_is_not_found_waits_for_a_person(when, heading):
    assert dated(when, heading=heading) == ("2028-05-10", "proposed", False)


def test_a_day_counted_from_something_named_goes_to_infer_first():
    def ask(line, so_far):
        return {"anchor": "museum", "offset_days": 1, "reason": line["when"]}

    assert dated("the day after the concert", infer=ask) == ("2028-05-10", "inferred", False)


def test_the_next_day_after_a_date_that_waits_waits_too():
    draft = [{"text": "Concert", "date": "2028-05-07"},
             {"text": "Picnic", "when": "the day after the concert"},
             {"text": "Walk", "when": "next day"}]  # fmt: skip
    lines, _ = complete_dates(draft, start="2028-05-06")
    assert [(ln["date"], ln["date_confirmed"]) for ln in lines[1:]] == [
        ("2028-05-08", False), ("2028-05-09", False),
    ]  # fmt: skip
    draft[1]["date_confirmed"] = True
    lines, _ = complete_dates(draft, start="2028-05-06")
    assert (lines[2]["date_source"], lines[2]["date_confirmed"]) == ("relative", True)


@pytest.mark.parametrize(
    "when",
    ["the day after", "the day after, early", "The day after at 10", "the day after in the morning",
     "the day after breakfast", "the day after breakfast at 9", "the day after that", "next day", "the following day after lunch",
     "le lendemain", "le lendemain à 10h", "le lendemain de 9h à 11h", "le lendemain de bonne heure",
     "il giorno dopo", "il giorno dopo alle 10", "il giorno dopo la colazione",
     "al día siguiente a las 10", "al día siguiente a las diez", "al día siguiente a la una",
     "al día siguiente al amanecer", "no dia seguinte às 10", "no dia seguinte à tarde",
     "no dia seguinte ao meio-dia", "am nächsten Tag", "am nächsten Tag nach 10 Uhr",
     "am nächsten Tag nach dem Frühstück", "am nächsten Tag nach 10.30 Uhr"],
)  # fmt: skip
def test_the_next_day_follows_the_previous_item(when):
    assert dated(when) == ("2028-05-10", "relative", True)


def test_a_weekday_in_the_name_is_the_first_after_the_previous_item():
    draft = [{"text": "Museum", "date": "2028-05-09"},
             {"text": "Picnic", "when": "the day after the Wednesday gala"}]  # fmt: skip
    last = complete_dates(draft, start="2028-05-06", end="2028-05-20")[0][-1]
    assert (last["date"], last["date_confirmed"]) == ("2028-05-11", False)


def test_a_date_before_the_phrase_is_read_when_both_agree():
    assert dated("8 May, the day after the concert") == ("2028-05-08", "read", True)
    assert dated("8 May, the day after the ball") == ("2028-05-08", "proposed", False)


def test_the_day_before_a_name_that_is_not_found():
    assert dated("the day before the ball") == ("2028-05-08", "proposed", False)


def test_the_last_item_of_the_name_is_meant():
    draft = [{"text": "Ferry", "date": "2028-05-07"}, {"text": "Ferry", "date": "2028-05-09"},
             {"text": "Walk", "when": "the day after the ferry"}]  # fmt: skip
    assert complete_dates(draft, start="2028-05-06")[0][-1]["date"] == "2028-05-10"


def test_a_dated_heading_settles_the_next_day_again():
    draft = [{"text": "Walk", "when": "the day after the ball"}, {"heading": "Wed 10 May"},
             {"text": "Swim", "when": "next day"}]  # fmt: skip
    last = complete_dates(draft, start="2028-05-06", end="2028-05-12")[0][-1]
    assert (last["date"], last["date_confirmed"]) == ("2028-05-11", True)


def test_a_long_phrase_takes_no_long_time():
    begun = time.perf_counter()
    dated("the next " * 20_000)
    assert time.perf_counter() - begun < 5


def test_the_phrases_can_be_turned_off():
    assert dated("the day after the ball", anchored_day={}) == ("2028-05-10", "relative", True)


def test_a_when_that_is_no_text_is_not_read_beside_a_date():
    lines, _ = complete_dates([{"text": "x", "date": "2028-05-07", "when": 10}], start="2028-05-06")
    assert lines[0]["date_source"] == "given"

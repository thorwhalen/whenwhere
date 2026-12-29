# SPDX-License-Identifier: MIT
"""Which number goes with which month, in a text with several of both (invented examples)."""

import pytest

from whenwhere import complete_dates, find_dates, read_date, validate_plan

SPRING = {"start": "2028-03-01", "end": "2028-06-30"}


def dates(text, **window):
    return [m["date"] for m in find_dates(text, **window) if m["kind"] == "date"]


@pytest.mark.parametrize(
    "text, expected",
    [
        ("May 7, May 9", ["05-07", "05-09"]),
        ("May 30 - June 2", ["05-30", "06-02"]),
        ("30 May - 2 June", ["05-30", "06-02"]),
        ("May 7 June 9", ["05-07", "06-09"]),
        ("7 May 9 June", ["05-07", "06-09"]),
        ("lunch at 10:30 May 8", ["05-08"]),
        ("départ 10h30 8 mai", ["05-08"]),
        ("Room 12, May 8", ["05-08"]),
        ("Gate B12 May 8", ["05-08"]),
        ("Day 1 May 7: Harbour. Day 2 May 8: Hills", ["05-07", "05-08"]),
        ("in May, 7 June and after", ["06-07"]),
        ("in May, 12 of us", ["05-12"]),  # still shown: a caller drops it more easily
        ("Rest day 7 May 9 am start", ["05-07"]),
        ("Free day 7 May 12 km walk", ["05-07"]),
        ("Labour Day 1 May 10 am parade", ["05-01"]),
        ("Harbour. Day 2 May 8", ["05-08"]),
        ("Day 1:20 May - Harbour", ["05-20"]),
        ("Festa 1° maggio 9 km", ["05-01"]),
        ("7\u2013May 9 am, 8-May, 9/May", ["05-07", "05-08", "05-09"]),
        ("Room 12\nMay 8", ["05-08"]),
        ("7 – Mai 2 Personen", ["05-07"]),
        ("7 – Mai 2 bis 4 Personen", ["05-07"]),
        ("Table for 2, May 25 €80", ["05-25"]),
        ("Check-out 7 May", ["05-07"]),
        ("we set 7 May; 2 nights ago 8 May", ["05-07", "05-08"]),
        ("mayo 30 - junio 2", ["05-30", "06-02"]),
        ("the next day May 8 we sail", ["05-08"]),
        ("le lendemain mai 8", ["05-08"]),
        ("May7 and Jun9", ["05-07", "06-09"]),
        ("7/5, puis 8 mai", ["05-07", "05-08"]),
        ("30 de mayo 7 de junio", ["05-30", "06-07"]),
        ("7 d'avril, 8 del mayo", ["04-07", "05-08"]),
    ],
)
def test_each_number_serves_one_month(text, expected):
    assert dates(text, **SPRING) == [f"2028-{d}" for d in expected]


@pytest.mark.parametrize(
    "text, mention",
    [
        ("El 7 de mayo, playa", "7 de mayo"),
        ("Dia 7 de maio, praia", "7 de maio"),
        ("il 7 di maggio", "7 di maggio"),
        ("on the 7th of May", "7th of May"),
        ("on May the 7th", "May the 7th"),
        ("7 de mayo de 2028, playa", "7 de mayo de 2028"),
        ("arrive 7 May 2028.", "7 May 2028."),
        ("arrive May 7,\n2028", "May 7,\n2028"),
        ("el 7 de mayo del 2028", "7 de mayo del 2028"),
    ],
)
def test_day_and_month_joined_by_a_word(text, mention):
    (m,) = find_dates(text, **SPRING)
    assert (m["text"], m["date"]) == (mention, "2028-05-07")
    assert text[slice(*m["span"])] == mention


@pytest.mark.parametrize("text", ["7 de mayo de 2031", "7 May 2031.", "May 7, 2031"])
def test_the_year_written_is_the_year_read(text):
    assert dates(f"Plan: {text}", **SPRING) == ["2031-05-07"]


@pytest.mark.parametrize(
    "text",
    [
        "Dinner 7 May. The 2019 vintage is open",
        "7 May, the 1950s diner",
        "7 May: the 2019 exhibition",
        "7 May, tel 0033612345678",
        "7 May " + "1" * 5000,
    ],
)
def test_another_number_is_not_the_year(text):
    assert dates(text, **SPRING)[0] == "2028-05-07"


def test_a_long_number_beside_the_month_is_no_year():
    assert str(read_date("7 May, tel 0033612345678", **SPRING)["date"]) == "2028-05-07"


def test_a_month_whose_day_is_taken_takes_no_other_number():
    assert "2028-05-09" not in dates("the night of 7/8 May 9 am", **SPRING)
    assert "2028-04-02" not in dates("Zimmer 14. 21 Apr, 2 Betten", **SPRING)


def test_a_whole_date_after_a_day_is_not_its_year():
    assert dates("7 May 2031-06-02", **SPRING) == ["2028-05-07", "2031-06-02"]


def test_mar_beside_a_time_is_a_weekday():
    assert [m["kind"] for m in find_dates("mar 9h30 visite", **SPRING)] == ["weekday"]


MONTH_FIRST = [
    ("mar 28", "apr 2", "03-28", "04-02"),
    ("mar 28", "april 2", "03-28", "04-02"),
    ("Mar 28", "Abr 2", "03-28", "04-02"),
    ("MAR 28", "ABR 2", "03-28", "04-02"),
    ("mar 28", "mar 30", "03-28", "03-30"),
    ("Abr 28", "May 2", "04-28", "05-02"),
    ("Mayo 30", "Jun 2", "05-30", "06-02"),
    ("Mai 30", "Juin 2", "05-30", "06-02"),
    ("Aug 28", "Sep 2", "08-28", "09-02"),
    ("Set 28", "Out 2", "09-28", "10-02"),
]


@pytest.mark.parametrize("sep", ["-", "–", "/", " ", " - ", ", ", " to ", "\n"])
@pytest.mark.parametrize("first, second, d1, d2", MONTH_FIRST)
def test_two_dates_with_the_month_first(first, second, d1, d2, sep):
    year = {"start": "2028-01-01", "end": "2028-12-31"}
    text = f"{first}{sep}{second}"
    assert dates(text, **year) == [f"2028-{d1}", f"2028-{d2}"]
    assert str(read_date(text, **year)["date"]) == f"2028-{d1}"


@pytest.mark.parametrize("price", [" $1,200 pp", " €450", " £ 450", ": $450"])
@pytest.mark.parametrize("sep", ["-", " - ", " – ", ", "])
@pytest.mark.parametrize("first, second, d1, d2", MONTH_FIRST)
def test_a_price_after_two_dates(first, second, d1, d2, sep, price):
    year = {"start": "2028-01-01", "end": "2028-12-31"}
    text = f"{first}{sep}{second}{price}"
    assert dates(text, **year) == [f"2028-{d1}", f"2028-{d2}"]
    assert str(read_date(text, **year)["date"]) == f"2028-{d1}"


def test_a_decimal_before_the_month_is_not_its_day():
    assert dates("departs 10.45 May 7", **SPRING)[-1] == "2028-05-07"


def test_mar_9_in_the_middle_of_a_text_is_march():
    trip = {"start": "2028-05-01", "end": "2028-05-20"}
    assert str(read_date("deposit paid mar 9", **trip)["date"]) == "2028-03-09"


def test_a_word_between_day_and_month():
    assert str(read_date("7 (Sun) May", **SPRING)["date"]) == "2028-05-07"
    assert dates("7 (Sun) May", **SPRING) == []


def test_source_check_sees_the_second_date():
    trip = {
        "start": "2028-05-06",
        "end": "2028-05-10",
        "items": [{"id": "1", "date": "2028-05-07"}],
    }
    found = validate_plan(trip, source="Ferry May 7, castle May 9", ref="2028-01-01")
    missed = [f.subject for f in found if f.check == "source-dates" and not f.ok]
    assert missed == ["May 9"]


@pytest.mark.parametrize(
    "text, date, weekday",
    [
        ("mar. 9 mai", "2028-05-09", 1),
        ("mar. 9 avril", "2028-04-09", 1),
        ("mar. 9 avril, 11 mai", "2028-04-09", 1),
        ("mar 9 de mayo", "2028-05-09", 1),
        ("mar 9 de may", "2028-05-09", 1),
        ("mar 9 may", "2028-05-09", 1),
        ("mar 9 may 9:30", "2028-05-09", 1),
        ("mar. le 9 mai", "2028-05-09", 1),
        ("mar 7 mar", "2028-03-07", 1),
        ("jeu. 9 mar.", "2028-03-09", 3),
        ("Mar 9", "2028-03-09", None),
        ("9 mar", "2028-03-09", None),
        ("Mar 9, May 11", "2028-03-09", None),
        ("Mar 9 May 11", "2028-03-09", None),
        ("Mar 9 - 11 May", "2028-03-09", None),
        ("Thu Mar 9", "2028-03-09", 3),
        ("mardi 9 mai", "2028-05-09", 1),
        ("9 mar. - 11 mai", "2028-03-09", None),
        ("Mar 9: table for 2, set menu", "2028-03-09", None),
        ("Mar 9: 12 set lunches", "2028-03-09", None),
        ("Mar 9 set menu", "2028-03-09", None),
        ("mar 9 may 10 h", "2028-05-09", 1),
        ("mar 9 jun. 25 €", "2028-06-09", 1),
        ("mar 9h30, 11 mai", "2028-05-11", 1),
    ],
)
def test_mar_is_march_or_tuesday(text, date, weekday):
    r = read_date(text, **SPRING)
    assert (str(r["date"]), r["weekday"]) == (date, weekday)
    assert dates(text, **SPRING)[0] == date


MAY = {"start": "2028-05-01", "end": "2028-05-20"}


@pytest.mark.parametrize("text", ["mar. 9", "mar 9", "mar. 9 soir"])
def test_mar_9_is_the_tuesday_inside_the_trip(text):
    r = read_date(text, **MAY)
    assert (str(r["date"]), r["weekday_ok"]) == ("2028-05-09", True)
    assert r["readings"] == ["2028-03-09", "2028-05-09"]


@pytest.mark.parametrize(
    "text", ["Mar 9", "Mar. 9", "9 mar.", "Thu Mar 9", "jeu. mar 9", "Mar 9th"]
)
def test_what_can_only_be_march_stays_outside_the_trip(text):
    r = read_date(text, **MAY)
    assert str(r["date"]) == "2028-03-09" and "outside" in r["basis"]


def test_mar_10_is_no_tuesday_of_the_trip():
    assert str(read_date("mar. 10", **MAY)["date"]) == "2028-03-10"


def test_items_under_a_heading_of_a_tuesday():
    draft = [{"heading": "lun. 8 mai"}, {"text": "Bac"}, {"heading": "mar. 9"}]
    lines, _ = complete_dates([*draft, {"text": "Fort"}], **MAY)
    assert [ln["date"][5:] for ln in lines] == ["05-08", "05-08", "05-09", "05-09"]


@pytest.mark.parametrize(
    "text",
    [
        "Mar 9 may work better for us",
        "Mar 9, may need to rebook",
        "cant do mar 9, may work the week after",
        "Mar 9th may work",
        "Fri Mar 9 may be better",
        "Mar 9: Avenida 9 de Julio walk",
        "Mar 9 - Plaza 25 de Mayo",
        "Mar 9, Piazza 4 Novembre",
        "Mar 9 lunch, Via 25 Aprile",
        "Mar 9, 2028: Avenida 9 de Julio",
        "Thu Mar 9: Plaza 2 de Mayo",
        "Thu Mar 9, 2 Mai",
        "Mar 9:10 km walk",
        "Mar 9 to 11 mai",
        "Mar 9, 2 ago",
        "9 de mar 11 mai",
    ],
)
def test_march_stays_beside_other_words(text):
    assert dates(text, **SPRING)[0] == "2028-03-09"
    assert str(read_date(text, **SPRING)["date"]) == "2028-03-09"


def test_lower_case_mar_beside_a_word_english_has_too():
    assert str(read_date("mar 9 set", **SPRING)["date"]) == "2028-09-09"


def test_mar_9_is_no_weekday_mismatch():
    assert read_date("Mar 9 2028")["weekday_ok"] is None  # a Thursday
    assert read_date("Tue Mar 9 2028")["weekday_ok"] is False


@pytest.mark.parametrize(
    "text",
    [
        "mar. 9 – jeu. 11 mai",
        "mar. 9 - mar. 16 mai",
        "mar 9-11 mai",
        "mar 9, jue 11 may",
        "mar. 9 - jeu. 11 mai 2 pers",
        "mar. 9, mer. 10, jeu. 11 mai",
        "mar 9 al jue 11 de mayo",
        "mar. 9 et 10 mai",
        "mar. 9 et mercredi 10 et jeudi 11 mai",
    ],
)
def test_a_range_that_names_its_month_at_the_end_is_not_in_march(text):
    assert all(d.startswith("2028-05") for d in dates(text, **SPRING))
    assert str(read_date(text, **SPRING)["date"]).startswith("2028-05")


@pytest.mark.parametrize("text", ["Mar 9 in Mai Chau", "Mar 9\n11 mai"])
def test_mar_stays_march_beside_an_unrelated_month_word(text):
    assert dates(text, **SPRING)[0] == "2028-03-09"


@pytest.mark.parametrize("text", ["May ² 7 June", "ﾞ 7 June", "a 5² m room, 7 June"])
def test_odd_characters_are_only_words(text):
    assert dates(text, **SPRING) == ["2028-06-07"]
    assert str(read_date(text, **SPRING)["date"]) == "2028-06-07"


@pytest.mark.parametrize("sep", [" / ", " - ", ", ", " . "])
@pytest.mark.parametrize(
    "count",
    ["5 nights", "3 days", "4 people", "2 guests", "3 pax", "5 noches", "2 nuits"],
)
@pytest.mark.parametrize(
    "text, expected",
    [
        ("Apr 2", ["2028-04-02"]),
        ("Mar 28 - Apr 2", ["2028-03-28", "2028-04-02"]),
        ("Mar 28", ["2028-03-28"]),
        ("mar 28", ["2028-03-28"]),
        ("2 May", ["2028-05-02"]),
    ],
)
def test_a_count_after_a_date(text, expected, sep, count):
    assert dates(f"{text}{sep}{count}", **SPRING) == expected


@pytest.mark.parametrize(
    "text",
    [
        "Apr. 2 / 5 NIGHTS",
        "Apr 2\u00a0/\u00a05\u00a0nights",
        "Apr 2 / 5 nights, 2 people",
        "Apr 2 / 5 nights / 2 people",
    ],
)
def test_a_count_after_a_date_in_other_dress(text):
    assert dates(text, **SPRING) == ["2028-04-02"]
    assert dates(text.replace("Apr", "Mar"), **SPRING) == ["2028-03-02"]


@pytest.mark.parametrize(
    "text",
    [
        "Hotel 2/5 nights",
        "Hotel 2 / 5 nights",
        "mar 2/5 notti",
        "Mar 2/5 notti",
        "Apr 2 / 5 / 28 people",
        "April\t2 / 5\tNight train to Rome",
        "April   2 / 5   Day trip",
        "Arrival 28 Apr\t2/5\tNight train home",
        "Hi June 2/5 night works for us",
        "Arrive 2/5, 5 nights",
        "2/5 5 nights",
        "Easter Apr 2/5",
        "Apr 2 / 5 daytrip",
        "Trips in April\n2 / 5 day tour",
        "April 2 / 5\nNights booked at the mill",
        "Check-in 29/4\nCheck-out 2/5\nNights: 3\nGuests: 2",
        "Check-out 2/5 Nights 3",
        "Check-out 2/5 Guests: 2",
        "Check out\t2/5\nNights\t3",
        "Check Out 2/5 guests leave by 11",
        "Check-out 2/5 day room until 18:00",
        "Date set 2/5\nGuests 12",
        "Check-out 2 / 5 nights",
        "2 weeks ago 2/5 people came",
        "Move out 2/5\n\nDay 4: rest",
        "April 2 / 5 Day 2",
        "April 2 / 5\nPersons: 2",
        "April 2 / 5 Guests: 2",
    ],
)
def test_a_numeric_date_beside_a_count(text):
    assert "2028-05-02" in dates(text, locale="fr", **SPRING)


def test_a_date_written_month_first_beside_a_night():
    text = "April 4/28 night flight\nMay\t5/2\tDay trip to Siena"
    assert dates(text, locale="en-US", **SPRING) == ["2028-04-28", "2028-05-02"]

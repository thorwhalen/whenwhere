# SPDX-License-Identifier: MIT
"""Several days under one month name, and numbers that are no day (invented examples)."""

import pytest

from whenwhere import find_dates, read_date, validate_plan

YEAR = {"start": "2028-03-01", "end": "2028-12-31"}


def found(text, **window):
    """``{written: date}`` of the dates of ``text``, each checked against its span."""
    ms = [m for m in find_dates(text, **(window or YEAR)) if m["kind"] == "date"]
    assert all(text[slice(*m["span"])] == m["text"] for m in ms)
    return [(m["text"], m["date"] and m["date"][5:]) for m in ms]


@pytest.mark.parametrize(
    "text, expected",
    [
        ("7, 8 et 9 mai", [("7", "05-07"), ("8", "05-08"), ("9 mai", "05-09")]),
        ("5, 7 and 9 May", [("5", "05-05"), ("7", "05-07"), ("9 May", "05-09")]),
        ("7, 8, 9 May", [("7", "05-07"), ("8", "05-08"), ("9 May", "05-09")]),
        ("May 7-9", [("May 7", "05-07"), ("9", "05-09")]),
        ("May 7, 8 and 9", [("May 7", "05-07"), ("8", "05-08"), ("9", "05-09")]),
        ("7. und 8. Mai", [("7.", "05-07"), ("8. Mai", "05-08")]),
        ("7-9 May", [("7", "05-07"), ("9 May", "05-09")]),
        ("7 – 9 May", [("7", "05-07"), ("9 May", "05-09")]),
        ("del 7 al 9 de mayo", [("7", "05-07"), ("9 de mayo", "05-09")]),
        ("le 7 et le 9 mai", [("7", "05-07"), ("9 mai", "05-09")]),
        ("7 & 9 May", [("7", "05-07"), ("9 May", "05-09")]),
        ("7th to 9th May", [("7th", "05-07"), ("9th May", "05-09")]),
        ("mar. 9 - jeu. 11 mai", [("9", "05-09"), ("11 mai", "05-11")]),
        ("Fri 5, Sat 6 and Sun 7 May", [("5", "05-05"), ("6", "05-06"), ("7 May", "05-07")]),
        ("28 and 30 April, 2 May", [("28", "04-28"), ("30 April", "04-30"), ("2 May", "05-02")]),
        ("May 7-9, June 2 & 3", [("May 7", "05-07"), ("9", "05-09"), ("June 2", "06-02"), ("3", "06-03")]),
    ],
)  # fmt: skip
def test_every_day_under_one_month(text, expected):
    assert found(text) == expected


@pytest.mark.parametrize(
    "text, days",
    [
        ("7-9 May 2031", ["2031-05-07", "2031-05-09"]),
        ("May 7-9, 2031", ["2031-05-07", "2031-05-09"]),
        ("7, 8 et 9 mai 2031", ["2031-05-07", "2031-05-08", "2031-05-09"]),
    ],
)
def test_the_year_of_a_list_is_the_year_of_each_day(text, days):
    assert [m["date"] for m in find_dates(text, **YEAR)] == days


@pytest.mark.parametrize(
    "text, only",
    [
        ("Room 12, 7 May", "05-07"),
        ("Room 6, 7 May", "05-07"),
        ("Room 4 - 7 May", "05-07"),
        ("Table for 2, 7 May", "05-07"),
        ("Zimmer 4 und 7 Mai", "05-07"),
        ("9 am - 10 May", "05-10"),
        ("2 adults and 7 May", "05-07"),
        ("$5 - 7 May", "05-07"),
        ("B5 - 7 May", "05-07"),
        ("1,200 - 7 May", "05-07"),
        ("5\n7 May", "05-07"),
        ("5 7 May", "05-07"),
        ("5\t- 7 May", "05-07"),
        ("9 - 7 May", "05-07"),
        ("5 or so, 7 May", "05-07"),
        ("7 May - 9", "05-07"),
        ("May 7 - 9 am", "05-07"),
        ("May 7 - 10 people", "05-07"),
        ("May 7 - 10 km walk", "05-07"),
        ("May 7 - 8.50 pp", "05-07"),
        ("May 7 - 8:30 start", "05-07"),
        ("May 7 - 9% off", "05-07"),
        ("May 7, 9, 12 on the list", "05-07"),
        ("May 7, 1,200 m up", "05-07"),
    ],
)
def test_a_number_beside_a_date_is_no_day(text, only):
    # "8.50" alone is a numeric date that fits no month: shown, without a date
    assert [d for _, d in found(text) if d] == [only]


def test_a_day_that_may_be_a_count_is_not_sure():
    def sure(text):
        return [m["date"][5:] for m in find_dates(text, **YEAR, min_confidence="high")]

    assert sure("May 7 and 8 friends") == ["05-07"]
    assert sure("May 7 and 8") == ["05-07", "05-08"]
    assert sure("2, 7 and 8 June") == ["06-07", "06-08"]
    assert sure("6, 7 and 8 June") == ["06-06", "06-07", "06-08"]


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Day 3. 7 May", ["05-07"]),
        ("3. 7 May: Harbour", ["05-07"]),
        ("3. 7-9 May: Harbour", ["05-07", "05-09"]),
        ("3. 7 May 2028", ["05-07"]),
        ("mar. 9 mai 2 nuits", ["05-09"]),
        ("mar 9 may 2 noches", ["05-09"]),
        ("mar. 9 mai 25 € 2 pers", ["05-09"]),
        ("dom ago 13-mar ago 15", ["08-13", "08-15"]),
        ("Room 12 May 7 - May 9", ["05-07", "05-09"]),
        ("Dinner $25 May 7 - May 9", ["05-07", "05-09"]),
        ("28 Apr 2 / 5 night train", ["04-28", "05-02"]),
        ("Apr 2 / 5 night stay", ["04-02"]),
        ("Mar 2 / 5 día libre", ["05-02"]),
        ("Mar 28 - Apr 2/5 nights", ["03-28", "04-02"]),
        ("Mar 28 - Apr 2/1 night", ["03-28", "04-02"]),
        ("10:30 May 2 people", ["05-02"]),
        ("May 8 7th people", ["05-08"]),
    ],
)
def test_a_count_or_a_heading_number_is_no_day(text, expected):
    assert [d for _, d in found(text, **YEAR, locale="en-GB")] == expected


@pytest.mark.parametrize("text", ["3.7. arrival", "on 3. 7 we sail", "3. 7 may be late"])
def test_a_numeric_date_stays_one(text):
    assert [d for _, d in found(text, **YEAR, locale="de-DE")] == ["07-03"]


def test_read_date_reads_a_tuesday_with_a_count_after_it():
    r = read_date("mar. 9 mai 2 nuits", **YEAR)
    assert (str(r["date"]), r["weekday"]) == ("2028-05-09", 1)


def test_source_check_names_each_day_of_a_list():
    trip = {
        "start": "2028-05-06",
        "end": "2028-05-10",
        "items": [{"id": "1", "date": "2028-05-07"}],
    }
    fs = validate_plan(trip, source="Porto on 7, 8 and 9 May", ref="2028-01-01")
    missed = [f.message for f in fs if f.check == "source-dates" and not f.ok]
    assert [m.split()[3] for m in missed] == ["2028-05-08,", "2028-05-09,"]


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Lunch for 4\nMay 1 Day trip to Sintra", ["05-01"]),
        ("Room 12, May 7 guests arrive", ["05-07"]),
        ("Week 2: June 13\tguests arrive", ["06-13"]),
        ("Day 3 Apr 2 / 5 night stay", ["04-02"]),
        ("Room 12 Apr 2 / 5 night stay", ["04-12"]),
        ("Fri Mar 9 / 5 día libre", ["03-09"]),
    ],
)
def test_a_count_after_a_date_adds_no_other_number(text, expected):
    assert [d for _, d in found(text) if d] == expected


@pytest.mark.parametrize(
    "text",
    ["May 7-9, 2000 m climb", "May 7 - 9\n4000-123 Porto", "May 7 - 9 (2100 kr)", "May 7-9 2000 ISK",
     "May 7 to 9\n\n2045 dinner", "May 7-9 1200 m walk"],
)  # fmt: skip
def test_a_number_after_a_list_is_not_its_year(text):
    assert found(text) == [("May 7", "05-07"), ("9", "05-09")]
    assert {m["date"][:4] for m in find_dates(text, **YEAR)} == {"2028"}


@pytest.mark.parametrize(
    "text",
    ["Día 2 - 7 de mayo", "Dia 2 - 7 de maio", "Jour 2 – 7 mai", "Tag 2 - 7. Mai", "Giorno 2 - 7 maggio",
     "Week 2 - 7 May", "Etappe 3 - 7. Mai", "Nights: 3 - 7 May", "Room no. 4 - 7 May",
     "Dinner for 2 - 7 May", "Dinner at 6 - 7 May", "Rooms 4 and 6, 7 May", "Open 9 to 17, 7 May",
     "Open 9 to 17 - 7 May", "May 7 - 10 Uhr", "May 7 - 10 o'clock", "May 7 - 12 EUR", "May 7 - 23°C",
     "May 7 - 10A Oak Street", "May 7 - 8 1/2 hours", "May 7 - 9 to 11 am", "May 7 - 9-11 am museum",
     "May 7 - 10, 11 or 12 pm", "May 7 - 9 to 5", "May 7 - 10 to 12 museum"],
)  # fmt: skip
def test_a_label_a_time_or_a_measure_starts_no_list(text):
    assert [d for _, d in found(text) if d] == ["05-07"]
    assert [d for _, d in found(f"2 June 2028\n{text}") if d] == ["06-02", "05-07"]


@pytest.mark.parametrize("text", ["Porto 5 - 7 May", "Calle Mayor 5 - 7 de mayo", "May 7 - 20 Hill Road",
                                  "tel 555 01 5 - 7 May"])
def test_a_number_beside_an_unknown_word_is_not_sure(text):
    assert len(found(text)) == 2
    assert [m["date"][5:] for m in find_dates(text, **YEAR, min_confidence="high")] == ["05-07"]


@pytest.mark.parametrize(
    "text",
    ["May 7-9 - 2 nights", "May 7 - 9 - 2 nights", "May 7 to 9 2 nights", "May 7-9 - 10:30",
     "May 7-9 - 11 museum", "3 nights 7-9 May", "9 am - 7 and 9 May", "10:30 - 7 & 9 May",
     "vom 7. bis zum 9. Mai", "from 7 to 9 May", "dia 7 e 9 de maio", "May 7-9 Porto"],
)  # fmt: skip
def test_a_list_beside_a_count_or_a_time_is_whole(text):
    assert [d for _, d in found(text) if d] == ["05-07", "05-09"]


@pytest.mark.parametrize(
    "text, sure, not_sure",
    [
        ("Hill Road 14, 15-17 May", ["05-15", "05-17"], ["05-14"]),
        ("Calle Alta 14, 15 y 16 de mayo", ["05-15", "05-16"], ["05-14"]),
        ("Lunch 12-14, 15 and 16 May", ["05-15", "05-16"], ["05-12", "05-14"]),
        ("Open 9-12, 13 and 14 May", ["05-13", "05-14"], ["05-09", "05-12"]),
        ("Room 12, 14-16 May", ["05-16"], ["05-14"]),
        ("Tag 3, 7.-9. Mai", ["05-09"], ["05-07"]),
        ("Jour 3, 7 et 9 juin", ["06-09"], ["06-07"]),
        ("May 7, 8 to 10", ["05-07"], ["05-08", "05-10"]),
        ("7 May 5 - 9 - 11 May", ["05-07", "05-11"], ["05-09"]),
        ("Suites 5 and 6, 7-9 May", ["05-07", "05-09"], ["05-05", "05-06"]),
        ("Líneas 5 y 6, 7 y 8 de mayo", ["05-07", "05-08"], ["05-05", "05-06"]),
        ("Porto 5, 6 and 7 May", ["05-06", "05-07"], ["05-05"]),
        ("Pax 2 and 7 May", ["05-07"], []),
        ("Open 9 to 17, 18 May", ["05-18"], []),
        ("on Sat 5, 6 and 7 May", ["05-05", "05-06", "05-07"], []),
        ("from 5 - 7 May", ["05-05", "05-07"], []),
        ("between the 5 and the 7 May", ["05-05", "05-07"], []),
        ("dia 5, 6 e 7 de maio", ["05-07"], ["05-05", "05-06"]),
    ],
)
def test_how_sure_a_listed_day_is(text, sure, not_sure):
    ms = [m for m in find_dates(text, **YEAR) if m["date"]]
    by = {c: [m["date"][5:] for m in ms if m["confidence"] == c] for c in ("high", "low")}
    assert (by["high"], by["low"]) == (sure, not_sure)


@pytest.mark.parametrize("after", ["(Porto)", ": Porto", ", Porto", " - Porto", ".", ""])
def test_a_year_after_a_list_is_read(after):
    days = [m["date"] for m in find_dates(f"May 7-9, 2031 {after}", **YEAR)]
    assert days == ["2031-05-07", "2031-05-09"]


@pytest.mark.parametrize("text", ["May 7-9, 2031-32", "May 7-9 20:30", "May 7-9, 1200", "May 7-9 2100 guests",
     "May 7-9, 2010 Hill Road", "May 7-9 2000 Antwerp", "May 7-9, 2000 vertical metres",
     "May 7-9, 2030 hrs", "May 7-9, 2000–2800 m", "May 7-9 2000 / 2800 m", "May 7-9, 2000.50 EUR",
     "May 7-9, 2000,50 €", "May 7-9, 2000+ m"])
def test_other_numbers_after_a_list_are_no_year(text):
    assert {m["date"][:4] for m in find_dates(text, **YEAR) if m["date"]} == {"2028"}

# whenwhere

Spatio-temporal sanity checks for itineraries: is each date inside the trip, each time plausible for what happens then, each place open, each place near where the traveller is that day, and each leg feasible by its transport mode?

```default
pip install whenwhere
```

Validation here is **constraint checking**, not extraction: you hand it a trip that something (a person, a parser, a language model) already wrote down, and it says which constraints hold, which are violated, and which it could not check. Every answer is a `Finding` with its evidence and a **margin** (how far inside or outside the constraint, in days, minutes or kilometres), never a bare yes/no. Pure Python standard library.

## Quick start

```python
from whenwhere import validate, problems

trip = {
    "start": "2028-10-06", "end": "2028-10-09",
    "days": {"2028-10-07": {"base": {"name": "North", "lat": -29.90, "lon": -71.25}}},
    "items": [
        {"id": "1", "date": "2028-10-07", "start": "02:00", "end": "03:00",
         "title": "Museum", "category": "museum",
         "place": {"name": "Museum", "lat": -29.91, "lon": -71.25},
         "opening_hours": "Tu-Su 10:00-18:00"},
        {"id": "2", "date": "2028-10-11", "title": "Boat trip"},
    ],
}
for f in problems(validate(trip)):
    print(f.check, f.subject, f.message)
# within-trip     item 2 (Boat trip)  2028-10-11 is 2 day(s) after the trip ends (2028-10-09)
# plausible-time  item 1 (Museum)     02:00 is outside the usual 09:00-19:00 for a museum
# open-during     item 1 (Museum)     closed at 02:00 on Saturday (Tu-Su 10:00-18:00)
```

From the command line (add `--json` for agents):

```default
whenwhere validate trip.json --unknown
whenwhere travel-time -29.90,-71.25 -33.45,-70.67 --mode train
whenwhere open "Mo-Fr 09:00-17:00" 2028-10-08T10:00
whenwhere time 02:00 museum
whenwhere heading "Tuesday, 14 March - Night train"
```

## The checks

| Check                   | Constraint                                                       | Tune with                                        |
|-------------------------|------------------------------------------------------------------|--------------------------------------------------|
| `check_within_trip`     | each item’s date (and `end_date`) is one of the trip’s days      | `severity`                                       |
| `check_plausible_dates` | the trip’s dates are not typos (a wrong year or century)         | `ref`, `max_past`, `max_future`                  |
| `check_order`           | items end after they start; timed items do not overlap           |                                                  |
| `check_times`           | start time plausible for the category (no museum at 02:00)       | `windows`, `exempt_categories`                   |
| `check_opening_hours`   | the visit fits the place’s opening hours (OSM syntax)            | `hours_parser`, `closed_on`, `default_visit_min` |
| `check_place_vs_base`   | an activity is near the day’s base (distance, or region)         | `max_km`, `transit_categories`                   |
| `check_legs`            | consecutive items leave enough time to travel by the stated mode | `router`, `modes`, `walk_km`                     |

`validate_plan` adds, among others, `check_day_coverage` and `check_source_dates` (no day and no date of the source text is without an item). Travel with an `end_date` (a night train) is on both its days. A day inside a cruise or a tour (`spanning_categories`), and the last day of any longer item but travel, is `unknown`: more may be missing on it. A day with nothing but a hotel is still reported.

A date, a time or a mode that cannot be read (“9am”, “7 Oct”, “metro”) does not stop the others: each check that needed it answers `unknown` for that item or leg, and `validate` names each field that a chosen check needed once, as a violation of `fields`. For more modes pass `modes={**DFLT_MODES, ...}` or `router=`.

`validate(trip, checks=..., **params)` runs them and passes each the parameters it names. A check is a plain function `(trip, **params) -> list[Finding]`, so adding your own is writing one function.

## Reading dates as people write them

```python
from whenwhere import read_date, complete_dates

read_date("07/05", start="2028-05-03", end="2028-05-12")["date"]   # 2028-05-07: the reading inside the trip
read_date("05/07", start="2028-05-01", end="2028-07-31")["basis"]  # 'both readings fall inside the trip: ask'
read_date("2 janvier", start="2028-12-29", end="2029-01-03")["date"]  # 2029-01-02 (the December-January turn)
read_date("Thursday", start="2028-05-01", end="2028-05-07")["date"]   # 2028-05-04
```

Month and weekday names are read in English, German, French, Italian, Spanish and Portuguese (`month_number`, `weekday_number`). A numeric date is read both ways and the trip settles it; if both readings fit, nothing is chosen. `complete_dates(draft, start=..., end=...)` dates every line of a draft (its own date, its day number, “the next day”, its heading, else a proposed date flagged for a person) and `completeness(findings)` says what share was read rather than proposed.

## Whole-plan checks and missed dates

```python
from whenwhere import validate_plan, find_dates, read_date

read_date("05/07", start="2028-05-01", end="2028-07-31", locale="fr-FR")["date"]  # 2028-07-05: the writer's locale breaks the tie
find_dates("Arrive 7 May, ferry 8/5, the day after the concert we rest",
           start="2028-05-06", end="2028-05-12")   # each mention: span, kind, confidence, date or what it needs
validate_plan(trip, source=sketch_text)            # line checks + dated, placed, day coverage, dates the source mentions that no item carries
```

```bash
whenwhere dates sketch.txt --start 2028-05-06 --end 2028-05-12 --locale en-US
whenwhere validate trip.json --source sketch.txt --unknown
```

A date that a model inferred (`complete_dates(..., infer=...)`, or an item’s `inferred` record: an anchor and an offset, a reason, the evidence) is kept with `date_source="inferred"` and stays an `unknown` finding until a person sets `date_confirmed`. The model names the anchor; the code computes the date.

## Estimates and seams

Travel times are **estimates**: great-circle distance × a detour factor ÷ a speed, plus a fixed overhead per mode (`DFLT_MODES`). Each mode has an optimistic and a typical speed; a leg is *violated* only when even the optimistic time does not fit, and a *warning* when the typical time does not. For real routes or timetables pass `router=` (a function `(a, b, mode) -> {"optimistic", "typical", "km"}`).

Opening hours use a built-in reader for the common subset of OpenStreetMap `opening_hours` (`24/7`, weekday ranges, several time ranges, `off`, rules that override earlier ones). Anything outside it (public-holiday rules, months, sunrise) yields an `unknown` finding, never a guess; pass `hours_parser=` for a full implementation and `closed_on=` for holidays.

The time windows per activity category (`DFLT_WINDOWS`) are generic defaults: pass `windows=` with your own.

Geocoding is not included: places carry `lat`/`lon` (or a `region` name for a coarser check).

## Also in the box

`day_heading` reads itinerary day headings (“Day 3”, “Days 2-3: Hill country”, “Tuesday, 14 March”, “Mar 9-11”, “2028-10-06”); `allen` gives Allen’s interval relation; `resolve_year` picks the year of a month/day near a reference date and says it had to choose; `haversine_km`, `estimate_minutes`, `open_at`, `open_during`, `plausible_time`, `plausible_date`.

## Place names and airports

`whenwhere.places` holds the lookups a model should not do from memory: one place under its local and English names (`same_place("München")` holds `"munich"`), the IATA codes of the scheduled airports serving a place (`airport_codes("Milan") == ("BGY", "LIN", "MXP")`, `country=` to keep same-named cities apart), and “airport” in the main languages (`AIRPORT_WORDS`). The airport table is built from [OurAirports](https://ourairports.com/data/) (public domain): `python -m whenwhere.places build airports.csv`.

> built 2026-12-29 20:34 UTC from 09514bc (master) · whenwhere 0.0.12. Details: build_info.json

# index.html.md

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


# api.html.md

# API reference

| [`whenwhere`](_autosummary/whenwhere.html.md#module-whenwhere)   | Spatio-temporal sanity checks for itineraries.   |
|-------------------------------------------------------------------------------|--------------------------------------------------|


# _autosummary/whenwhere.html.md

# whenwhere

Spatio-temporal sanity checks for itineraries.

Validation as constraint checking: given a trip (dates, timed items, places, transport
modes), say which constraints hold, which are violated, and which could not be checked, each
with its evidence and a margin. Pure Python standard library; every threshold is a keyword
argument and every data source (a router, an opening-hours parser, a holiday calendar) is a
seam with a working default.

```pycon
>>> from whenwhere import validate, problems
>>> trip = {"start": "2028-10-06", "end": "2028-10-08", "items": [
...     {"id": "1", "date": "2028-10-07", "start": "02:00", "category": "museum"}]}
>>> [f.message for f in problems(validate(trip, ref="2026-12-19"))]
['02:00 is outside the usual 09:00-19:00 for a museum']
```

### Modules

| [`base`](_autosummary/whenwhere.base.html.md#module-whenwhere.base)                    | The one record every check returns: a `Finding`.                                                                                                               |
|------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`completeness`](_autosummary/whenwhere.completeness.html.md#whenwhere.completeness)(findings) | The share of items whose date was read or confirmed (1.0 with no items).                                                                                       |
| [`dates`](_autosummary/whenwhere.dates.html.md#module-whenwhere.dates)                  | Dates: half-open intervals, Allen's relations, and the date checks.                                                                                            |
| [`forms`](_autosummary/whenwhere.forms.html.md#module-whenwhere.forms)                  | Turning a matched heading form into what the heading says.                                                                                                     |
| [`geo`](_autosummary/whenwhere.geo.html.md#module-whenwhere.geo)                      | Places and distances, and travel time by mode.                                                                                                                 |
| [`headings`](_autosummary/whenwhere.headings.html.md#module-whenwhere.headings)            | Reading day headings in itinerary drafts: "Day 3", "Days 2-3: Hill country", "Tuesday, 14 March", "Mar 9-11", "2028-10-06".                                    |
| [`hours`](_autosummary/whenwhere.hours.html.md#module-whenwhere.hours)                  | Times of day: plausible hours for a kind of activity, and opening hours.                                                                                       |
| [`itinerary`](_autosummary/whenwhere.itinerary.html.md#module-whenwhere.itinerary)          | Itinerary feasibility: run the date, time, place and travel checks over a whole trip.                                                                          |
| [`mentions`](_autosummary/whenwhere.mentions.html.md#module-whenwhere.mentions)            | Find every date mention in a text, with its span, kind and confidence.                                                                                         |
| [`places`](_autosummary/whenwhere.places.html.md#module-whenwhere.places)                | Place names: one place under its local and English names, and the airports that serve it.                                                                      |
| [`plan`](_autosummary/whenwhere.plan.html.md#module-whenwhere.plan)                    | Plan-level validation: over the whole itinerary, are the dates and places all present, clear and confirmed, and did the reading miss anything the source says? |
| [`reading`](_autosummary/whenwhere.reading.html.md#module-whenwhere.reading)              | Reading a date written by a person, settled by the trip it belongs to.                                                                                         |
| [`words`](_autosummary/whenwhere.words.html.md#module-whenwhere.words)                  | Month and weekday names in several languages, as numbers.                                                                                                      |


# _autosummary/whenwhere.base.html.md

# whenwhere.base

The one record every check returns: a [`Finding`](_autosummary/whenwhere.base.html.md#whenwhere.base.Finding).

A check never answers with a bare `bool`. It says what it checked, on what, whether the
constraint is `met`, `violated` or `unknown` (could not tell: missing data, an
unparsable value), how bad a violation is, the evidence it used, and a `margin`: how far
inside (positive) or outside (negative) the constraint the value sits, in the check’s unit.
The margin is what lets a caller rank findings and tune thresholds instead of arguing with a
yes/no.

```pycon
>>> f = Finding("within-trip", "item 3", VIOLATED, margin=-2, unit="days",
...             message="2 days after the trip ends")
>>> f.ok, f.to_dict()["outcome"]
(False, 'violated')
```

### Functions

| [`problems`](_autosummary/whenwhere.base.html.md#whenwhere.base.problems)(findings, \*[, include_unknown])   | The findings worth showing a person: violations, and optionally the unknowns.   |
|----------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------|

### Classes

| [`Finding`](_autosummary/whenwhere.base.html.md#whenwhere.base.Finding)(check, subject, outcome[, severity, ...])   | The result of one check on one subject (an item, a day, a leg).   |
|------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------|

### *class* whenwhere.base.Finding(check, subject, outcome, severity='error', message='', margin=None, unit='', evidence=dict())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

The result of one check on one subject (an item, a day, a leg).

#### *property* ok *: [bool](https://docs.python.org/3/builtins/functions.html#bool)*

True unless the constraint is violated (`unknown` is not a failure).

#### to_dict()

A JSON-ready dict.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`Any`](https://docs.python.org/3/library/typing.html#typing.Any)]

### whenwhere.base.problems(findings, `*`, include_unknown=False)

The findings worth showing a person: violations, and optionally the unknowns.

```pycon
>>> fs = [Finding("a", "x", MET), Finding("b", "x", VIOLATED), Finding("c", "x", UNKNOWN)]
>>> [f.check for f in problems(fs)], [f.check for f in problems(fs, include_unknown=True)]
(['b'], ['b', 'c'])
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Finding`](_autosummary/whenwhere.base.html.md#whenwhere.base.Finding)]


# _autosummary/whenwhere.completeness.html.md

# whenwhere.completeness

### whenwhere.completeness(findings)

The share of items whose date was read or confirmed (1.0 with no items).

```pycon
>>> completeness([Finding("date-complete", "a", "met"), Finding("date-complete", "b", "unknown")])
0.5
```

* **Return type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)


# _autosummary/whenwhere.dates.html.md

# whenwhere.dates

Dates: half-open intervals, Allen’s relations, and the date checks.

Conventions (the temporal-reasoning skill states them for agents):

- A span of days written `start` to `end` (both inclusive, as people write trips) is the
  half-open interval `[start, end + 1 day)`. Half-open intervals tile without overlaps or
  gaps, so “the day after the trip” is exactly `end + 1`.
- Comparisons return a margin, not a bare bool: [`within_trip()`](_autosummary/whenwhere.dates.html.md#whenwhere.dates.within_trip) says how many days inside
  (positive) or outside (negative) the trip a date sits.
- Never guess a year silently: [`resolve_year()`](_autosummary/whenwhere.dates.html.md#whenwhere.dates.resolve_year) returns the candidate *and* whether it
  had to choose.

Reading day headings in drafts lives in [`whenwhere.headings`](_autosummary/whenwhere.headings.html.md#module-whenwhere.headings).

### Module Attributes

| [`DFLT_MAX_PAST`](_autosummary/whenwhere.dates.html.md#whenwhere.dates.DFLT_MAX_PAST)   | How far from the reference date a date may sit before it looks like a typo.   |
|------------------------------------------------------------------|-------------------------------------------------------------------------------|

### Functions

| [`allen`](_autosummary/whenwhere.dates.html.md#whenwhere.dates.allen)(a, b)                                       | Allen's relation of half-open interval `a` to `b` (any comparable endpoints).   |
|----------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------|
| [`as_date`](_autosummary/whenwhere.dates.html.md#whenwhere.dates.as_date)(x)                                        | A `date` from a `date`, a `datetime` or an ISO string.                          |
| [`day_span`](_autosummary/whenwhere.dates.html.md#whenwhere.dates.day_span)(start, end)                              | The half-open interval of the days `start` to `end` inclusive.                  |
| [`plausible_date`](_autosummary/whenwhere.dates.html.md#whenwhere.dates.plausible_date)(date, \*[, ref, max_past, ...])    | Is `date` within a plausible window around `ref` (default: today)?              |
| [`resolve_year`](_autosummary/whenwhere.dates.html.md#whenwhere.dates.resolve_year)(month, day, \*, ref[, prefer])       | The date of `month`/`day` nearest `ref`, and whether a choice had to be made.   |
| [`within_trip`](_autosummary/whenwhere.dates.html.md#whenwhere.dates.within_trip)(date, start, end, \*[, subject, ...]) | Is `date` one of the trip's days (`start` to `end`, inclusive)?                 |

### whenwhere.dates.DFLT_MAX_PAST *= datetime.timedelta(days=9125)*

How far from the reference date a date may sit before it looks like a typo.

### whenwhere.dates.allen(a, b)

Allen’s relation of half-open interval `a` to `b` (any comparable endpoints).

```pycon
>>> allen((1, 3), (3, 5)), allen((1, 4), (3, 5)), allen((3, 4), (1, 5)), allen((1, 5), (1, 5))
('meets', 'overlaps', 'during', 'equals')
>>> allen((6, 7), (1, 5)), allen((1, 5), (2, 3))
('after', 'contains')
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### whenwhere.dates.as_date(x)

A `date` from a `date`, a `datetime` or an ISO string.

```pycon
>>> as_date("2028-10-06"), as_date(dt.datetime(2028, 10, 6, 23, 59))
(datetime.date(2028, 10, 6), datetime.date(2028, 10, 6))
```

* **Return type:**
  [`date`](https://docs.python.org/3/library/datetime.html#datetime.date)

### whenwhere.dates.day_span(start, end)

The half-open interval of the days `start` to `end` inclusive.

```pycon
>>> day_span("2028-10-06", "2028-10-08")
(datetime.date(2028, 10, 6), datetime.date(2028, 10, 9))
```

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`date`](https://docs.python.org/3/library/datetime.html#datetime.date), [`date`](https://docs.python.org/3/library/datetime.html#datetime.date)]

### whenwhere.dates.plausible_date(date, `*`, ref=None, max_past=datetime.timedelta(days=9125), max_future=datetime.timedelta(days=1095), subject='', severity='warning')

Is `date` within a plausible window around `ref` (default: today)?

Old dates are fine (past trips are real data); the default window only catches typos such
as a wrong century or a year off by ten. `None` for a bound removes it.

```pycon
>>> plausible_date("2028-10-06", ref="2026-12-19").outcome
'met'
>>> f = plausible_date("2072-10-06", ref="2026-12-19")
>>> f.outcome, f.message.split(" (")[0]
('violated', '2072-10-06 is 16728 day(s) in the future')
```

* **Return type:**
  [`Finding`](_autosummary/whenwhere.base.html.md#whenwhere.base.Finding)

### whenwhere.dates.resolve_year(month, day, `*`, ref, prefer='future')

The date of `month`/`day` nearest `ref`, and whether a choice had to be made.

`prefer="future"` picks the next occurrence on or after `ref` (a trip being planned);
`"past"` the last one on or before it (a trip being recorded). The bool is always
`True` (a year was chosen, not read) so a caller can surface the choice; it exists so
no code path forgets that. A day that no year has (31 June) raises `ValueError`.

```pycon
>>> resolve_year(3, 9, ref="2026-12-19")
(datetime.date(2027, 3, 9), True)
>>> resolve_year(12, 1, ref="2026-12-19", prefer="past")
(datetime.date(2026, 12, 1), True)
>>> resolve_year(6, 31, ref="2026-12-19")
Traceback (most recent call last):
    ...
ValueError: no year within 8 years after 2026-12-19 has month 6, day 31
```

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`date`](https://docs.python.org/3/library/datetime.html#datetime.date), [`bool`](https://docs.python.org/3/builtins/functions.html#bool)]

### whenwhere.dates.within_trip(date, start, end, `*`, subject='', severity='error')

Is `date` one of the trip’s days (`start` to `end`, inclusive)?

The margin is in days: the distance to the nearer edge, negative outside.

```pycon
>>> within_trip("2028-10-07", "2028-10-06", "2028-10-11").margin
1
>>> f = within_trip("2028-10-13", "2028-10-06", "2028-10-11")
>>> f.outcome, f.margin, f.message
('violated', -2, '2028-10-13 is 2 day(s) after the trip ends (2028-10-11)')
```

* **Return type:**
  [`Finding`](_autosummary/whenwhere.base.html.md#whenwhere.base.Finding)


# _autosummary/whenwhere.forms.html.md

# whenwhere.forms

Turning a matched heading form into what the heading says.

Patterns for day headings can be kept as data (a rule per form, with a plain-words
description and examples, such as `opsward.datarules.PatternRule`), so the patterns change
without touching code. A rule’s pattern names what it found with named groups; this module
reads those groups into the same answer [`whenwhere.headings.day_heading()`](_autosummary/whenwhere.headings.html.md#whenwhere.headings.day_heading) gives:

| group       | meaning                                                          |
|-------------|------------------------------------------------------------------|
| `day`       | a day number (“Day 3”)                                           |
| `day_end`   | the last day of a range (“Days 3-5”)                             |
| `month`     | a month, as a name in any language `month_of` reads, or a number |
| `dd`        | the day of the month                                             |
| `month_end` | the month of a range’s end (default: `month`)                    |
| `dd_end`    | the day of the month of a range’s end                            |
| `year`      | a four-digit year, when written                                  |
| `label`     | what follows: a place, a title                                   |
```pycon
>>> import re
>>> rx = re.compile(r"(?i)^(?P<dd>\d{1,2})\s+(?P<month>[a-z]+)\.?\s*[-:]?\s*(?P<label>.*)$")
>>> heading_from_groups(rx.match("14 March - Harbour").groupdict())
{'date': (3, 14), 'label': 'Harbour'}
>>> heading_from_groups(rx.match("31 Juneberry - Harbour").groupdict()) is None
True
```

### Functions

| [`heading_from_groups`](_autosummary/whenwhere.forms.html.md#whenwhere.forms.heading_from_groups)(groups, \*[, month_of])   | What a heading says, from a matched form's named groups, or None if it names no real day.   |
|------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------|

### whenwhere.forms.heading_from_groups(groups, `*`, month_of=None)

What a heading says, from a matched form’s named groups, or None if it names no real day.

The answer has the shape of [`whenwhere.headings.day_heading()`](_autosummary/whenwhere.headings.html.md#whenwhere.headings.day_heading)’s: `{"day",
"day_end"?, "label"}` for a numbered day, `{"date", "date_end"?, "year"?, "label"}` for a
dated one (`date` as `(month, day)`). A day range that ends where it starts, or
before, gives no `day_end`; a date range that ends where it starts gives no `date_end`
(one that ends “before” may cross the year end: the caller places it in a year). A month no reader knows, or a date that does not
exist (31 June), gives None: the form matched, but the line names no day.

```pycon
>>> heading_from_groups({"day": "2", "day_end": "4", "label": "Hill country "})
{'day': 2, 'label': 'Hill country', 'day_end': 4}
>>> heading_from_groups({"month": "Mar", "dd": "30", "month_end": "Apr", "dd_end": "2", "label": ""})
{'date': (3, 30), 'label': '', 'date_end': (4, 2)}
>>> heading_from_groups({"month": "10", "dd": "06", "year": "2028", "label": "Harbour"})
{'date': (10, 6), 'label': 'Harbour', 'year': 2028}
>>> heading_from_groups({"month": "Jun", "dd": "31", "label": "x"}) is None
True
>>> heading_from_groups({"label": "no day, no date"}) is None
True
```

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict) | [`None`](https://docs.python.org/3/builtins/constants.html#None)


# _autosummary/whenwhere.geo.html.md

# whenwhere.geo

Places and distances, and travel time by mode.

Geocoding is not here: a caller passes coordinates. A place is a `(lat, lon)` pair or a
mapping with `lat` and `lon` keys (and optionally `name` and `region`).

Travel time defaults to an *estimate*: great-circle distance times a detour factor, divided
by a speed, plus a fixed overhead (getting to the station, airport security). Each mode has an
**optimistic** speed (the fastest reasonable case: a lower bound on the time) and a
**typical** one. The feasibility checks flag a leg as violated only when even the optimistic
time does not fit, and warn when the typical time does not, so the estimate never invents an
impossibility that a real timetable would allow. Pass `router=` to use a real router
(OSRM, Valhalla, OpenRouteService, a timetable) instead.

### Module Attributes

| [`DFLT_MODES`](_autosummary/whenwhere.geo.html.md#whenwhere.geo.DFLT_MODES)   | Generic speed estimates per mode.                                                 |
|---------------------------------------------------------------|-----------------------------------------------------------------------------------|
| [`MODE_ALIASES`](_autosummary/whenwhere.geo.html.md#whenwhere.geo.MODE_ALIASES) | Other names people write for a mode.                                              |
| [`Router`](_autosummary/whenwhere.geo.html.md#whenwhere.geo.Router)       | A router answers `(a, b, mode) -> {"optimistic": min, "typical": min, "km": km}`. |

### Functions

| [`estimate_minutes`](_autosummary/whenwhere.geo.html.md#whenwhere.geo.estimate_minutes)(a, b, mode, \*[, modes])   | Optimistic and typical door-to-door minutes from `a` to `b` by `mode`.                  |
|----------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------|
| [`has_coordinates`](_autosummary/whenwhere.geo.html.md#whenwhere.geo.has_coordinates)(place)                      | True when [`latlon()`](_autosummary/whenwhere.geo.html.md#whenwhere.geo.latlon) can read the place. |
| [`haversine_km`](_autosummary/whenwhere.geo.html.md#whenwhere.geo.haversine_km)(a, b)                          | Great-circle distance in kilometres between two places.                                 |
| [`latlon`](_autosummary/whenwhere.geo.html.md#whenwhere.geo.latlon)(place)                               | `(lat, lon)` of a pair or a mapping with `lat`/`lon` keys.                              |
| [`mode_of`](_autosummary/whenwhere.geo.html.md#whenwhere.geo.mode_of)(name, \*[, modes])                  | The [`Mode`](_autosummary/whenwhere.geo.html.md#whenwhere.geo.Mode) for a name or alias.          |

### Classes

| [`Mode`](_autosummary/whenwhere.geo.html.md#whenwhere.geo.Mode)(optimistic_kmh, typical_kmh[, detour, ...])   | How fast a transport mode covers a great-circle distance (estimates, not timetables).   |
|-----------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------|

### whenwhere.geo.DFLT_MODES *: [dict](https://docs.python.org/3/builtins/stdtypes.html#dict)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [Mode](_autosummary/whenwhere.geo.html.md#whenwhere.geo.Mode)]* *= {'bike': Mode(optimistic_kmh=20, typical_kmh=15, detour=1.3, overhead_min=5, min_km=0.0), 'bus': Mode(optimistic_kmh=85, typical_kmh=55, detour=1.3, overhead_min=10, min_km=0.0), 'car': Mode(optimistic_kmh=100, typical_kmh=65, detour=1.3, overhead_min=10, min_km=0.0), 'ferry': Mode(optimistic_kmh=40, typical_kmh=25, detour=1.2, overhead_min=30, min_km=0.0), 'flight': Mode(optimistic_kmh=850, typical_kmh=700, detour=1.05, overhead_min=90, min_km=100), 'train': Mode(optimistic_kmh=250, typical_kmh=100, detour=1.2, overhead_min=20, min_km=0.0), 'walk': Mode(optimistic_kmh=5.5, typical_kmh=4.5, detour=1.3, overhead_min=0.0, min_km=0.0)}*

Generic speed estimates per mode. Replace or extend for a region or a client.

### whenwhere.geo.MODE_ALIASES *: [dict](https://docs.python.org/3/builtins/stdtypes.html#dict)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [str](https://docs.python.org/3/builtins/stdtypes.html#str)]* *= {'boat': 'ferry', 'coach': 'bus', 'cycle': 'bike', 'drive': 'car', 'fly': 'flight', 'high-speed train': 'train', 'on foot': 'walk', 'plane': 'flight', 'private car': 'car', 'rail': 'train', 'taxi': 'car', 'transfer': 'car'}*

Other names people write for a mode.

### *class* whenwhere.geo.Mode(optimistic_kmh, typical_kmh, detour=1.3, overhead_min=0.0, min_km=0.0)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

How fast a transport mode covers a great-circle distance (estimates, not timetables).

### whenwhere.geo.Router

A router answers `(a, b, mode) -> {"optimistic": min, "typical": min, "km": km}`.

alias of [`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[…], [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`float`](https://docs.python.org/3/builtins/functions.html#float)]]

### whenwhere.geo.estimate_minutes(a, b, mode, `*`, modes={'bike': Mode(optimistic_kmh=20, typical_kmh=15, detour=1.3, overhead_min=5, min_km=0.0), 'bus': Mode(optimistic_kmh=85, typical_kmh=55, detour=1.3, overhead_min=10, min_km=0.0), 'car': Mode(optimistic_kmh=100, typical_kmh=65, detour=1.3, overhead_min=10, min_km=0.0), 'ferry': Mode(optimistic_kmh=40, typical_kmh=25, detour=1.2, overhead_min=30, min_km=0.0), 'flight': Mode(optimistic_kmh=850, typical_kmh=700, detour=1.05, overhead_min=90, min_km=100), 'train': Mode(optimistic_kmh=250, typical_kmh=100, detour=1.2, overhead_min=20, min_km=0.0), 'walk': Mode(optimistic_kmh=5.5, typical_kmh=4.5, detour=1.3, overhead_min=0.0, min_km=0.0)})

Optimistic and typical door-to-door minutes from `a` to `b` by `mode`.

```pycon
>>> t = estimate_minutes((-33.45, -70.67), (-33.05, -71.62), "train")  # ~98 km
>>> round(t["optimistic"]), round(t["typical"]), round(t["km"])
(48, 91, 99)
```

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`float`](https://docs.python.org/3/builtins/functions.html#float)]

### whenwhere.geo.has_coordinates(place)

True when [`latlon()`](_autosummary/whenwhere.geo.html.md#whenwhere.geo.latlon) can read the place.

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### whenwhere.geo.haversine_km(a, b)

Great-circle distance in kilometres between two places.

```pycon
>>> round(haversine_km((48.8566, 2.3522), (51.5074, -0.1278)))  # two capitals
344
>>> haversine_km((0, 0), (0, 0))
0.0
```

* **Return type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

### whenwhere.geo.latlon(place)

`(lat, lon)` of a pair or a mapping with `lat`/`lon` keys.

```pycon
>>> latlon((-33.45, -70.67)), latlon({"name": "x", "lat": -33.45, "lon": -70.67})
((-33.45, -70.67), (-33.45, -70.67))
```

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`float`](https://docs.python.org/3/builtins/functions.html#float), [`float`](https://docs.python.org/3/builtins/functions.html#float)]

### whenwhere.geo.mode_of(name, `*`, modes={'bike': Mode(optimistic_kmh=20, typical_kmh=15, detour=1.3, overhead_min=5, min_km=0.0), 'bus': Mode(optimistic_kmh=85, typical_kmh=55, detour=1.3, overhead_min=10, min_km=0.0), 'car': Mode(optimistic_kmh=100, typical_kmh=65, detour=1.3, overhead_min=10, min_km=0.0), 'ferry': Mode(optimistic_kmh=40, typical_kmh=25, detour=1.2, overhead_min=30, min_km=0.0), 'flight': Mode(optimistic_kmh=850, typical_kmh=700, detour=1.05, overhead_min=90, min_km=100), 'train': Mode(optimistic_kmh=250, typical_kmh=100, detour=1.2, overhead_min=20, min_km=0.0), 'walk': Mode(optimistic_kmh=5.5, typical_kmh=4.5, detour=1.3, overhead_min=0.0, min_km=0.0)})

The [`Mode`](_autosummary/whenwhere.geo.html.md#whenwhere.geo.Mode) for a name or alias.

```pycon
>>> mode_of("Taxi") == DFLT_MODES["car"]
True
```

* **Return type:**
  [`Mode`](_autosummary/whenwhere.geo.html.md#whenwhere.geo.Mode)


# _autosummary/whenwhere.headings.html.md

# whenwhere.headings

Reading day headings in itinerary drafts: “Day 3”, “Days 2-3: Hill country”,
“Tuesday, 14 March”, “Mar 9-11”, “2028-10-06”.

Parsing prose is a different job from checking intervals (`whenwhere.dates`), so it lives
here. [`day_heading()`](_autosummary/whenwhere.headings.html.md#whenwhere.headings.day_heading) says what a heading says (a day number, a date, a range, a label)
and never interprets it; [`shift_date()`](_autosummary/whenwhere.headings.html.md#whenwhere.headings.shift_date) moves a `MM-DD` by days in a counting year.

### Module Attributes

| [`DFLT_COUNTING_YEAR`](_autosummary/whenwhere.headings.html.md#whenwhere.headings.DFLT_COUNTING_YEAR)       | a common year (February has 28 days).                                                                                                                                |
|---------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`UNITS`](_autosummary/whenwhere.headings.html.md#whenwhere.headings.UNITS)                    | a unit after the second number unmakes the range.                                                                                                                    |
| [`MAX_BULLET_HEADING_WORDS`](_autosummary/whenwhere.headings.html.md#whenwhere.headings.MAX_BULLET_HEADING_WORDS) | A dated line in a bullet is a heading only when its text after the date is this short.                                                                               |
| [`MAX_DATED_HEADING_WORDS`](_autosummary/whenwhere.headings.html.md#whenwhere.headings.MAX_DATED_HEADING_WORDS)  | A dated line is a heading only when what follows the date reads as a heading, not a sentence: this short, no final full stop, not starting with a verb or a pronoun. |

### Functions

| [`day_heading`](_autosummary/whenwhere.headings.html.md#whenwhere.headings.day_heading)(line, \*[, bullet])    | What a day heading says, or None: `{"day", "day_end"?, "date"?, "date_end"?, "label"}`.   |
|-------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------|
| [`shift_date`](_autosummary/whenwhere.headings.html.md#whenwhere.headings.shift_date)(mmdd, days, \*[, year]) | A day's `MM-DD` moved by `days`, counted in `year`.                                       |

### whenwhere.headings.DFLT_COUNTING_YEAR *= 2001*

a common year (February has 28 days).

* **Type:**
  The year headings are counted in when none is given

### whenwhere.headings.MAX_BULLET_HEADING_WORDS *= 4*

A dated line in a bullet is a heading only when its text after the date is this short.

### whenwhere.headings.MAX_DATED_HEADING_WORDS *= 8*

A dated line is a heading only when what follows the date reads as a heading, not a
sentence: this short, no final full stop, not starting with a verb or a pronoun.

### whenwhere.headings.UNITS *= '(?:h|hrs?|hours?|km|kms|mi|miles?|mins?|minutes?|nights?|pm|am)'*

a unit after the second number unmakes the range.

* **Type:**
  ”Day 4 - 5 km walk” is day 4, not days 4 to 5

### whenwhere.headings.day_heading(line, `*`, bullet=False)

What a day heading says, or None: `{"day", "day_end"?, "date"?, "date_end"?, "label"}`.

Numbered (“Day 3”, “Days 2-3: Hill country”) gives `day`; dated (“Mar 9 Harbour”,
“Tuesday, 14 March”, “Mar 9-11 Uplands”, “2028-10-06”) gives `date` as `(month, day)`
and no `day`: the caller numbers it from the first dated heading. A dated line in a
bullet counts only when what follows the date is short (`MAX_BULLET_HEADING_WORDS`).

```pycon
>>> h = day_heading("Days 2–3: Hill country")
>>> h["day"], h["day_end"]
(2, 3)
>>> day_heading("Tuesday, 14 March – Night train")["date"]
(3, 14)
>>> day_heading("Mar 9-11 Uplands")["date_end"], day_heading("Mar 9 Harbour")["label"]
((3, 11), 'Harbour')
>>> day_heading("Marigold walk") is None
True
>>> [day_heading(x) for x in ("Marigold Inn, 2 nights", "Mar 9 is when we land.", "Junebug cafe")]
[None, None, None]
>>> day_heading("Day 4 - 5 km walk to the lighthouse")
{'day': 4, 'label': '5 km walk to the lighthouse'}
```

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict) | [`None`](https://docs.python.org/3/builtins/constants.html#None)

### whenwhere.headings.shift_date(mmdd, days, `*`, year=2001)

A day’s `MM-DD` moved by `days`, counted in `year`.

```pycon
>>> shift_date("12-30", 3), shift_date("10-06", -2), shift_date("02-28", 1)
('01-02', '10-04', '03-01')
>>> shift_date("02-28", 1, year=2028)
'02-29'
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)


# _autosummary/whenwhere.hours.html.md

# whenwhere.hours

Times of day: plausible hours for a kind of activity, and opening hours.

Two different questions, kept apart:

- [`plausible_time()`](_autosummary/whenwhere.hours.html.md#whenwhere.hours.plausible_time): is 02:00 a plausible time to *visit a museum* at all? Answered from
  a table of windows per activity category ([`DFLT_WINDOWS`](_autosummary/whenwhere.hours.html.md#whenwhere.hours.DFLT_WINDOWS)), which a caller replaces or
  extends: the table is a default, not the truth about any one place.
- [`open_at()`](_autosummary/whenwhere.hours.html.md#whenwhere.hours.open_at) / [`open_during()`](_autosummary/whenwhere.hours.html.md#whenwhere.hours.open_during): is *this* place open then? Answered from its opening
  hours in the OpenStreetMap `opening_hours` syntax (“Mo-Fr 09:00-17:00; Sa 10:00-14:00”).
  The built-in parser ([`parse_opening_hours()`](_autosummary/whenwhere.hours.html.md#whenwhere.hours.parse_opening_hours)) reads a common subset and says
  `unknown` on anything else; pass `parser=` to use a full implementation.

Times are minutes since midnight internally; a window that crosses midnight (“22:00-02:00”)
ends after 1440.

### Module Attributes

| [`DFLT_WINDOWS`](_autosummary/whenwhere.hours.html.md#whenwhere.hours.DFLT_WINDOWS)   | Plausible local-time windows per activity category, as `"HH:MM-HH:MM"`.   |
|-----------------------------------------------------------------|---------------------------------------------------------------------------|

### Functions

| [`as_minutes`](_autosummary/whenwhere.hours.html.md#whenwhere.hours.as_minutes)(t)                                     | Minutes since midnight from `"HH:MM"`, a `time` or a `datetime`.              |
|----------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------|
| [`open_at`](_autosummary/whenwhere.hours.html.md#whenwhere.hours.open_at)(when, opening_hours, \*[, parser, ...])   | Is a place with `opening_hours` open at local time `when`?                    |
| [`open_during`](_autosummary/whenwhere.hours.html.md#whenwhere.hours.open_during)(start, end, opening_hours, \*[, ...]) | Is the place open for the whole visit `start` to `end` (same opening window)? |
| [`parse_opening_hours`](_autosummary/whenwhere.hours.html.md#whenwhere.hours.parse_opening_hours)(spec)                         | A common subset of OpenStreetMap `opening_hours`, as windows per weekday.     |
| [`parse_window`](_autosummary/whenwhere.hours.html.md#whenwhere.hours.parse_window)(window)                              | `"HH:MM-HH:MM"` as minutes; an end at or before the start crosses midnight.   |
| [`plausible_time`](_autosummary/whenwhere.hours.html.md#whenwhere.hours.plausible_time)(t, category, \*[, windows, ...])   | Is local time `t` plausible for an activity of `category`?                    |

### whenwhere.hours.DFLT_WINDOWS *: [dict](https://docs.python.org/3/builtins/stdtypes.html#dict)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [str](https://docs.python.org/3/builtins/stdtypes.html#str)]* *= {'activity': '07:00-22:00', 'bar': '16:00-03:00', 'breakfast': '06:00-11:00', 'check-in': '12:00-23:59', 'check-out': '05:00-12:00', 'dinner': '17:00-23:30', 'flight': '00:00-24:00', 'lunch': '11:00-15:30', 'meal': '06:00-23:59', 'museum': '09:00-19:00', 'shop': '08:00-21:00', 'show': '10:00-23:59', 'sight': '07:00-21:00', 'tour': '07:00-21:00', 'train': '04:00-01:00', 'transfer': '00:00-24:00'}*

Plausible local-time windows per activity category, as `"HH:MM-HH:MM"`. Generic defaults:
a client or a dataset with real hours should override them.

### whenwhere.hours.as_minutes(t)

Minutes since midnight from `"HH:MM"`, a `time` or a `datetime`.

```pycon
>>> as_minutes("09:30"), as_minutes(dt.time(23, 59)), as_minutes("24:00")
(570, 1439, 1440)
```

* **Return type:**
  [`int`](https://docs.python.org/3/builtins/functions.html#int)

### whenwhere.hours.open_at(when, opening_hours, \*, parser=<function parse_opening_hours>, closed_on=None, subject='', severity='error')

Is a place with `opening_hours` open at local time `when`?

`closed_on` is an optional predicate for exceptional closures (public holidays, a
seasonal closure); it wins over the weekly hours.

```pycon
>>> open_at(dt.datetime(2028, 10, 6, 10, 0), "Mo-Fr 09:00-17:00").outcome
'met'
>>> f = open_at(dt.datetime(2028, 10, 8, 10, 0), "Mo-Fr 09:00-17:00")
>>> f.outcome, f.message
('violated', 'closed on Sunday (Mo-Fr 09:00-17:00)')
>>> open_at(dt.datetime(2028, 10, 6, 10, 0), "PH off; sunrise-sunset").outcome
'unknown'
```

* **Return type:**
  [`Finding`](_autosummary/whenwhere.base.html.md#whenwhere.base.Finding)

### whenwhere.hours.open_during(start, end, opening_hours, \*, parser=<function parse_opening_hours>, closed_on=None, subject='', severity='error')

Is the place open for the whole visit `start` to `end` (same opening window)?

```pycon
>>> d = dt.datetime
>>> open_during(d(2028, 10, 6, 16, 0), d(2028, 10, 6, 18, 0), "Mo-Fr 09:00-17:00").message
'the visit ends 60 minutes after closing (17:00)'
```

* **Return type:**
  [`Finding`](_autosummary/whenwhere.base.html.md#whenwhere.base.Finding)

### whenwhere.hours.parse_opening_hours(spec)

A common subset of OpenStreetMap `opening_hours`, as windows per weekday.

Reads `24/7`, rules separated by `;`, weekday lists and ranges (`Mo-Fr`,
`Mo,We`, `Fr-Mo`), one or more time ranges, and `off` / `closed`. A later rule
replaces earlier ones for the days it names, as in OSM. Anything else (public-holiday
rules, months, week numbers, sunrise) raises `ValueError`: the checks turn that into an
`unknown` finding rather than a guess.

```pycon
>>> h = parse_opening_hours("Mo-Fr 09:00-17:00; Sa 10:00-14:00; Su off")
>>> h[0], h[5], h[6]
([(540, 1020)], [(600, 840)], [])
>>> parse_opening_hours("24/7")[3]
[(0, 1440)]
>>> parse_opening_hours("Tu-Su 10:00-18:00")[0]
[]
```

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`int`](https://docs.python.org/3/builtins/functions.html#int), [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`int`](https://docs.python.org/3/builtins/functions.html#int), [`int`](https://docs.python.org/3/builtins/functions.html#int)]]]

### whenwhere.hours.parse_window(window)

`"HH:MM-HH:MM"` as minutes; an end at or before the start crosses midnight.

```pycon
>>> parse_window("09:00-17:00"), parse_window("22:00-02:00")
((540, 1020), (1320, 1560))
```

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`int`](https://docs.python.org/3/builtins/functions.html#int), [`int`](https://docs.python.org/3/builtins/functions.html#int)]

### whenwhere.hours.plausible_time(t, category, `*`, windows={'activity': '07:00-22:00', 'bar': '16:00-03:00', 'breakfast': '06:00-11:00', 'check-in': '12:00-23:59', 'check-out': '05:00-12:00', 'dinner': '17:00-23:30', 'flight': '00:00-24:00', 'lunch': '11:00-15:30', 'meal': '06:00-23:59', 'museum': '09:00-19:00', 'shop': '08:00-21:00', 'show': '10:00-23:59', 'sight': '07:00-21:00', 'tour': '07:00-21:00', 'train': '04:00-01:00', 'transfer': '00:00-24:00'}, subject='', severity='warning')

Is local time `t` plausible for an activity of `category`?

```pycon
>>> plausible_time("10:30", "museum").outcome
'met'
>>> f = plausible_time("02:00", "museum")
>>> f.outcome, f.margin
('violated', -420)
>>> plausible_time("01:00", "bar").outcome, plausible_time("10:00", "zorbing").outcome
('met', 'unknown')
```

* **Return type:**
  [`Finding`](_autosummary/whenwhere.base.html.md#whenwhere.base.Finding)


# _autosummary/whenwhere.itinerary.html.md

# whenwhere.itinerary

Itinerary feasibility: run the date, time, place and travel checks over a whole trip.

An itinerary is plain data (JSON-ready), so an agent, a planner or a test can build one:

```default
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
```

Item fields, all optional except `id`: `date` (ISO), `end_date` (an item that ends on a
later day, such as an overnight flight), `start` / `end` (local `HH:MM`), `category`,
`place`, `opening_hours` (OSM syntax), `mode` (how the traveller reaches this item from
the previous one). A day’s `base` is where the traveller sleeps or is based that day.

[`validate()`](_autosummary/whenwhere.itinerary.html.md#whenwhere.itinerary.validate) runs every check in [`DFLT_CHECKS`](_autosummary/whenwhere.itinerary.html.md#whenwhere.itinerary.DFLT_CHECKS) and returns their findings. Each
check is a plain function `(itinerary, **params) -> list[Finding]`: pass `checks=` to
choose them, and keyword arguments to tune them (a check takes the parameters it names and
ignores the rest). Items whose category is in `exempt_categories` (markers, comments,
notes) are skipped by the time and place checks, so a note that only marks a moment is not
mistaken for an activity.

A date, a time or a mode that cannot be read (“9am”, “7 Oct”, “metro”) does not stop the
others: each check that needed it says `unknown` for that item or leg, and [`validate()`](_autosummary/whenwhere.itinerary.html.md#whenwhere.itinerary.validate)
names each field that a chosen check needed once, as a violation of `fields`.

### Module Attributes

| [`DFLT_EXEMPT_CATEGORIES`](_autosummary/whenwhere.itinerary.html.md#whenwhere.itinerary.DFLT_EXEMPT_CATEGORIES)   | no time or place checks.                                                                                     |
|---------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------|
| [`DFLT_TRANSIT_CATEGORIES`](_autosummary/whenwhere.itinerary.html.md#whenwhere.itinerary.DFLT_TRANSIT_CATEGORIES)  | they may be far from the day's base.                                                                         |
| [`DFLT_SPANNING_CATEGORIES`](_autosummary/whenwhere.itinerary.html.md#whenwhere.itinerary.DFLT_SPANNING_CATEGORIES) | Categories of an item that fills the days from its `date` to its `end_date`.                                 |
| [`DFLT_MAX_DAY_RADIUS_KM`](_autosummary/whenwhere.itinerary.html.md#whenwhere.itinerary.DFLT_MAX_DAY_RADIUS_KM)   | How far from the day's base an activity may be before it looks like the wrong day.                           |
| [`DFLT_WALK_KM`](_autosummary/whenwhere.itinerary.html.md#whenwhere.itinerary.DFLT_WALK_KM)             | Below this distance a leg with no stated mode is assumed walked; above, driven.                              |
| [`DFLT_CHECKS`](_autosummary/whenwhere.itinerary.html.md#whenwhere.itinerary.DFLT_CHECKS)              | The checks [`validate()`](_autosummary/whenwhere.itinerary.html.md#whenwhere.itinerary.validate) runs by default, by name for the CLI. |

### Functions

| [`check_legs`](_autosummary/whenwhere.itinerary.html.md#whenwhere.itinerary.check_legs)(it, \*[, router, modes, walk_km, ...])   | Consecutive timed items leave enough time to travel between them by the stated mode.   |
|------------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------|
| [`check_opening_hours`](_autosummary/whenwhere.itinerary.html.md#whenwhere.itinerary.check_opening_hours)(it, \*[, hours_parser, ...])    | Each item with known opening hours is visited while the place is open.                 |
| [`check_order`](_autosummary/whenwhere.itinerary.html.md#whenwhere.itinerary.check_order)(it, \*[, severity])                     | Each item ends after it starts, and timed items of a day do not overlap.               |
| [`check_place_vs_base`](_autosummary/whenwhere.itinerary.html.md#whenwhere.itinerary.check_place_vs_base)(it, \*[, max_km, ...])          | Each activity is near where the itinerary has the traveller that day.                  |
| [`check_plausible_dates`](_autosummary/whenwhere.itinerary.html.md#whenwhere.itinerary.check_plausible_dates)(it, \*[, ref, ...])           | The trip's own dates are not typos (a wrong year, a wrong century).                    |
| [`check_times`](_autosummary/whenwhere.itinerary.html.md#whenwhere.itinerary.check_times)(it, \*[, windows, exempt_categories])   | Each item's start time is plausible for its category (no museum at 02:00).             |
| [`check_within_trip`](_autosummary/whenwhere.itinerary.html.md#whenwhere.itinerary.check_within_trip)(it, \*[, severity])               | Every dated item falls on one of the trip's days.                                      |
| [`validate`](_autosummary/whenwhere.itinerary.html.md#whenwhere.itinerary.validate)(it, \*[, checks])                          | Run `checks` over itinerary `it`; each check receives the `params` it names.           |

### whenwhere.itinerary.DFLT_CHECKS *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[Callable](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[..., [list](https://docs.python.org/3/builtins/stdtypes.html#list)[[Finding](_autosummary/whenwhere.base.html.md#whenwhere.base.Finding)]], ...]* *= (<function check_within_trip>, <function check_plausible_dates>, <function check_order>, <function check_times>, <function check_opening_hours>, <function check_place_vs_base>, <function check_legs>)*

The checks [`validate()`](_autosummary/whenwhere.itinerary.html.md#whenwhere.itinerary.validate) runs by default, by name for the CLI.

### whenwhere.itinerary.DFLT_EXEMPT_CATEGORIES *= frozenset({'comment', 'marker', 'note'})*

no time or place checks.

* **Type:**
  Categories that mark a moment rather than an activity

### whenwhere.itinerary.DFLT_MAX_DAY_RADIUS_KM *= 120.0*

How far from the day’s base an activity may be before it looks like the wrong day.

### whenwhere.itinerary.DFLT_SPANNING_CATEGORIES *= frozenset({'bus', 'conference', 'cruise', 'drive', 'expedition', 'ferry', 'festival', 'flight', 'retreat', 'safari', 'tour', 'train', 'transfer', 'transit', 'trek'})*

Categories of an item that fills the days from its `date` to its `end_date`. Any other
(a hotel, a hired car, a pass) is booked for those days and says nothing of what is done.

### whenwhere.itinerary.DFLT_TRANSIT_CATEGORIES *= frozenset({'bus', 'car', 'drive', 'ferry', 'flight', 'train', 'transfer', 'transit'})*

they may be far from the day’s base.

* **Type:**
  Categories that move the traveller

### whenwhere.itinerary.DFLT_WALK_KM *= 1.5*

Below this distance a leg with no stated mode is assumed walked; above, driven.

### whenwhere.itinerary.check_legs(it, `*`, router=None, modes={'bike': Mode(optimistic_kmh=20, typical_kmh=15, detour=1.3, overhead_min=5, min_km=0.0), 'bus': Mode(optimistic_kmh=85, typical_kmh=55, detour=1.3, overhead_min=10, min_km=0.0), 'car': Mode(optimistic_kmh=100, typical_kmh=65, detour=1.3, overhead_min=10, min_km=0.0), 'ferry': Mode(optimistic_kmh=40, typical_kmh=25, detour=1.2, overhead_min=30, min_km=0.0), 'flight': Mode(optimistic_kmh=850, typical_kmh=700, detour=1.05, overhead_min=90, min_km=100), 'train': Mode(optimistic_kmh=250, typical_kmh=100, detour=1.2, overhead_min=20, min_km=0.0), 'walk': Mode(optimistic_kmh=5.5, typical_kmh=4.5, detour=1.3, overhead_min=0.0, min_km=0.0)}, walk_km=1.5, exempt_categories=frozenset({'comment', 'marker', 'note'}), severity='error')

Consecutive timed items leave enough time to travel between them by the stated mode.

Violated when even the optimistic estimate does not fit the gap; a warning when only the
typical one does not. The mode is the next item’s `mode`; without one, legs shorter
than `walk_km` are walked and longer ones driven (and the finding says it assumed). A
leg is `unknown` when `modes` has no speed for its mode (a `router` gets any mode),
or when an item whose time cannot be read may stand between its two ends (one whose date
cannot be read may stand on any leg).

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Finding`](_autosummary/whenwhere.base.html.md#whenwhere.base.Finding)]

### whenwhere.itinerary.check_opening_hours(it, `*`, hours_parser=None, closed_on=None, default_visit_min=60, exempt_categories=frozenset({'comment', 'marker', 'note'}))

Each item with known opening hours is visited while the place is open.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Finding`](_autosummary/whenwhere.base.html.md#whenwhere.base.Finding)]

### whenwhere.itinerary.check_order(it, `*`, severity='error')

Each item ends after it starts, and timed items of a day do not overlap.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Finding`](_autosummary/whenwhere.base.html.md#whenwhere.base.Finding)]

### whenwhere.itinerary.check_place_vs_base(it, `*`, max_km=120.0, exempt_categories=frozenset({'comment', 'marker', 'note'}), transit_categories=frozenset({'bus', 'car', 'drive', 'ferry', 'flight', 'train', 'transfer', 'transit'}), severity='error')

Each activity is near where the itinerary has the traveller that day.

Compares an item’s place with its day’s `base` (by distance when both have
coordinates, by `region` when both name one). Transit items are skipped, and so is a
day with transit on it (the traveller is moving, so two regions are expected).

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Finding`](_autosummary/whenwhere.base.html.md#whenwhere.base.Finding)]

### whenwhere.itinerary.check_plausible_dates(it, `*`, ref=None, max_past=datetime.timedelta(days=9125), max_future=datetime.timedelta(days=1095))

The trip’s own dates are not typos (a wrong year, a wrong century).

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Finding`](_autosummary/whenwhere.base.html.md#whenwhere.base.Finding)]

### whenwhere.itinerary.check_times(it, `*`, windows={'activity': '07:00-22:00', 'bar': '16:00-03:00', 'breakfast': '06:00-11:00', 'check-in': '12:00-23:59', 'check-out': '05:00-12:00', 'dinner': '17:00-23:30', 'flight': '00:00-24:00', 'lunch': '11:00-15:30', 'meal': '06:00-23:59', 'museum': '09:00-19:00', 'shop': '08:00-21:00', 'show': '10:00-23:59', 'sight': '07:00-21:00', 'tour': '07:00-21:00', 'train': '04:00-01:00', 'transfer': '00:00-24:00'}, exempt_categories=frozenset({'comment', 'marker', 'note'}))

Each item’s start time is plausible for its category (no museum at 02:00).

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Finding`](_autosummary/whenwhere.base.html.md#whenwhere.base.Finding)]

### whenwhere.itinerary.check_within_trip(it, `*`, severity='error')

Every dated item falls on one of the trip’s days.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Finding`](_autosummary/whenwhere.base.html.md#whenwhere.base.Finding)]

### whenwhere.itinerary.validate(it, \*, checks=(<function check_within_trip>, <function check_plausible_dates>, <function check_order>, <function check_times>, <function check_opening_hours>, <function check_place_vs_base>, <function check_legs>), \*\*params)

Run `checks` over itinerary `it`; each check receives the `params` it names.

A parameter that no selected check takes raises `TypeError` (a typo never passes
silently). A parameter several checks name (`severity`, `exempt_categories`) goes to
each of them. A field that one of `checks` needed and could not read comes first,
once, as a violation of `fields`.

```pycon
>>> it = {"start": "2028-10-06", "end": "2028-10-08", "items": [
...     {"id": "1", "date": "2028-10-07", "start": "02:00", "category": "museum"},
...     {"id": "2", "date": "2028-10-10", "start": "10:00", "category": "museum"}]}
>>> [(f.check, f.subject) for f in validate(it, ref="2026-12-19") if not f.ok]
[('within-trip', 'item 2'), ('plausible-time', 'item 1')]
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Finding`](_autosummary/whenwhere.base.html.md#whenwhere.base.Finding)]


# _autosummary/whenwhere.mentions.html.md

# whenwhere.mentions

Find every date mention in a text, with its span, kind and confidence.

[`find_dates()`](_autosummary/whenwhere.mentions.html.md#whenwhere.mentions.find_dates) scans free text (a sketch, an email, a supplier’s confirmation) for what
looks like a date: ISO dates, numeric dates, a day number next to a month name in any of the
reader’s six languages, weekday names, and relative phrases (“the next day”, “the day after
the concert”, “le lendemain”). Days listed under one month (“7, 8 et 9 mai”, “May 7-9”) are
a mention each; a range gives its two ends, not the days between, which are not written.
It finds; it does not decide. Each mention is resolved with
[`whenwhere.reading.read_date()`](_autosummary/whenwhere.reading.html.md#whenwhere.reading.read_date) when a trip window is given, and a relative one is left
for an anchor (`needs_anchor`).

Some month and weekday abbreviations are also ordinary words (“may”, “set”, “out”, “ago”,
“sun”); a mention built on one written in lower case gets `confidence="low"`. What to do with
low-confidence mentions is the caller’s choice, and a choice of error costs: keep them when a
missed date is the expensive error, drop them (`min_confidence="high"`) when a false date
is.

```pycon
>>> [(m["text"], m["kind"], m["date"]) for m in find_dates(
...     "Arrive 7 May, ferry 8/5, the day after the concert we rest; Sunday free.",
...     start="2028-05-06", end="2028-05-12")]
[('7 May', 'date', '2028-05-07'), ('8/5', 'date', '2028-05-08'),
 ('the day after the concert', 'relative', None), ('Sunday', 'weekday', '2028-05-07')]
>>> [(m["text"], m["confidence"]) for m in find_dates("we may stay 3 out of 5 nights")]
[('3 out', 'low')]
>>> find_dates("we may stay 3 out of 5 nights", min_confidence="high")
[]
```

### Module Attributes

| [`DFLT_RISKY_WORDS`](_autosummary/whenwhere.mentions.html.md#whenwhere.mentions.DFLT_RISKY_WORDS)   | Abbreviations that are also common words in one of the languages read.   |
|---------------------------------------------------------------------|--------------------------------------------------------------------------|
| [`DFLT_RELATIVE`](_autosummary/whenwhere.mentions.html.md#whenwhere.mentions.DFLT_RELATIVE)      | (regex, offset in days from the anchor, or None when unknown).           |

### Functions

| [`find_dates`](_autosummary/whenwhere.mentions.html.md#whenwhere.mentions.find_dates)(text, \*[, start, end, locale, ...])   | Every date mention in `text`, in order: `{text, span, kind, confidence, date, basis, readings, ambiguous, needs_anchor, offset_days}`.   |
|----------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------|

### whenwhere.mentions.DFLT_RELATIVE *= (("\\\\bthe day (?:after|before) (?:the |our |his |her |their )?[\\\\w'-]+", None), ('\\\\b(?:the )?(?:next|following) (?:day|morning|evening)\\\\b', 1), ('\\\\bthe day after\\\\b', 1), ('\\\\btomorrow\\\\b', 1), ('\\\\byesterday\\\\b', -1), ('\\\\b(?:am )?(?:nächsten|folgenden) tag\\\\b', 1), ('\\\\blendemain\\\\b', 1), ('\\\\bla veille\\\\b', -1), ('\\\\bil giorno (?:dopo|seguente)\\\\b', 1), ('\\\\bel día siguiente\\\\b', 1), ('\\\\bno dia seguinte\\\\b', 1))*

(regex, offset in days from the anchor, or None when unknown).

* **Type:**
  Relative date phrases

### whenwhere.mentions.DFLT_RISKY_WORDS *= frozenset({'ago', 'dec', 'dim', 'dom', 'fri', 'gen', 'gio', 'jan', 'jue', 'jun', 'lun', 'mag', 'mai', 'mar', 'may', 'mer', 'mon', 'nov', 'oct', 'out', 'qua', 'sam', 'sat', 'seg', 'set', 'sex', 'sun', 'ter', 'thu', 'tue', 'ven', 'vie', 'wed'})*

Abbreviations that are also common words in one of the languages read.

### whenwhere.mentions.find_dates(text, `*`, start=None, end=None, locale=None, min_confidence='low', risky_words=frozenset({'ago', 'dec', 'dim', 'dom', 'fri', 'gen', 'gio', 'jan', 'jue', 'jun', 'lun', 'mag', 'mai', 'mar', 'may', 'mer', 'mon', 'nov', 'oct', 'out', 'qua', 'sam', 'sat', 'seg', 'set', 'sex', 'sun', 'ter', 'thu', 'tue', 'ven', 'vie', 'wed'}), relative=(("\\\\bthe day (?:after|before) (?:the |our |his |her |their )?[\\\\w'-]+", None), ('\\\\b(?:the )?(?:next|following) (?:day|morning|evening)\\\\b', 1), ('\\\\bthe day after\\\\b', 1), ('\\\\btomorrow\\\\b', 1), ('\\\\byesterday\\\\b', -1), ('\\\\b(?:am )?(?:nächsten|folgenden) tag\\\\b', 1), ('\\\\blendemain\\\\b', 1), ('\\\\bla veille\\\\b', -1), ('\\\\bil giorno (?:dopo|seguente)\\\\b', 1), ('\\\\bel día siguiente\\\\b', 1), ('\\\\bno dia seguinte\\\\b', 1)))

Every date mention in `text`, in order: `{text, span, kind, confidence, date,
basis, readings, ambiguous, needs_anchor, offset_days}`.

`kind` is `date`, `weekday` or `relative`. `date` is the ISO date when the
mention resolves (needs `start`/`end` for numeric and weekday mentions), else None.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)]


# _autosummary/whenwhere.places.html.md

# whenwhere.places

Place names: one place under its local and English names, and the airports that serve it.

Lookups a model should not do from memory (a wrong spelling or a forgotten airport code
silently finds nothing), kept as data:

- [`same_place()`](_autosummary/whenwhere.places.html.md#whenwhere.places.same_place) gives every name of a place, folded: `same_place("München")` holds
  `"munich"`. The groups are hand-kept in `data/place_aliases.json`.
- [`airport_codes()`](_autosummary/whenwhere.places.html.md#whenwhere.places.airport_codes) gives the IATA codes of the airports with scheduled service that
  serve a place: `airport_codes("Munich") == ("MUC",)`. The table, `data/airports.json`,
  is built from OurAirports (public domain) by `python -m whenwhere.places build airports.csv`.
- [`AIRPORT_WORDS`](_autosummary/whenwhere.places.html.md#whenwhere.places.AIRPORT_WORDS) is “airport” in the languages a booking is likely written in, and
  [`airport_terms()`](_autosummary/whenwhere.places.html.md#whenwhere.places.airport_terms) is everything that may name a place’s airport in free text.

Every comparison goes through [`fold()`](_autosummary/whenwhere.places.html.md#whenwhere.places.fold) (case, accents, spacing).

```pycon
>>> sorted(same_place("Nürnberg"))
['nuernberg', 'nuremberg', 'nurnberg']
>>> airport_codes("München")
('MUC',)
>>> "flughafen" in AIRPORT_WORDS
True
```

### Module Attributes

| [`AIRPORT_WORDS`](_autosummary/whenwhere.places.html.md#whenwhere.places.AIRPORT_WORDS)   | "Airport", folded, in the languages a booking is likely written in.   |
|------------------------------------------------------------------|-----------------------------------------------------------------------|

### Functions

| [`airport_codes`](_autosummary/whenwhere.places.html.md#whenwhere.places.airport_codes)(place, \*[, country])   | IATA codes of the scheduled airports serving `place` (any of its names), large ones first; only those in `country` (ISO 3166 alpha-2) when given.   |
|----------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------|
| [`airport_terms`](_autosummary/whenwhere.places.html.md#whenwhere.places.airport_terms)(place, \*[, country])   | What may name `place`'s airport in free text: its IATA codes, then the airport words.                                                               |
| [`build_airports`](_autosummary/whenwhere.places.html.md#whenwhere.places.build_airports)(csv_path, \*[, types]) | The rows of `data/airports.json` from OurAirports' `airports.csv`: `[iata, name, municipality, iso_country, type, other places it serves]`.         |
| [`fold`](_autosummary/whenwhere.places.html.md#whenwhere.places.fold)(text)                            | Lower case, accents off, spacing collapsed: the one comparison every lookup here uses.                                                              |
| [`same_place`](_autosummary/whenwhere.places.html.md#whenwhere.places.same_place)(name)                      | Every folded name of the place `name` names (itself at least).                                                                                      |

### whenwhere.places.AIRPORT_WORDS *: [frozenset](https://docs.python.org/3/builtins/stdtypes.html#frozenset)[[str](https://docs.python.org/3/builtins/stdtypes.html#str)]* *= frozenset({'aerodrom', 'aerodromio', 'aerodromo', 'aeroport', 'aeroporto', 'aeroportul', 'aeropuerto', 'airport', 'flughafen', 'flugplatz', 'flugvollur', 'flygplats', 'havaalani', 'havalimani', 'lentoasema', 'letisko', 'letiste', 'lotnisko', 'luchthaven', 'lufthavn', 'repuloter', 'zracna luka'})*

“Airport”, folded, in the languages a booking is likely written in.

### whenwhere.places.airport_codes(place, `*`, country=None)

IATA codes of the scheduled airports serving `place` (any of its names), large ones first;
only those in `country` (ISO 3166 alpha-2) when given.

```pycon
>>> airport_codes("Milan")
('BGY', 'LIN', 'MXP')
>>> airport_codes("Rome", country="IT")
('CIA', 'FCO')
```

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

### whenwhere.places.airport_terms(place, `*`, country=None)

What may name `place`’s airport in free text: its IATA codes, then the airport words.

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

### whenwhere.places.build_airports(csv_path, `*`, types=('large_airport', 'medium_airport'))

The rows of `data/airports.json` from OurAirports’ `airports.csv`:
`[iata, name, municipality, iso_country, type, other places it serves]`.

“Other places” are the keywords OurAirports gives that are not codes (Malpensa’s “Milano”).

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`list`](https://docs.python.org/3/builtins/stdtypes.html#list)]

### whenwhere.places.fold(text)

Lower case, accents off, spacing collapsed: the one comparison every lookup here uses.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### whenwhere.places.same_place(name)

Every folded name of the place `name` names (itself at least).

* **Return type:**
  [`frozenset`](https://docs.python.org/3/builtins/stdtypes.html#frozenset)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]


# _autosummary/whenwhere.plan.html.md

# whenwhere.plan

Plan-level validation: over the whole itinerary, are the dates and places all present,
clear and confirmed, and did the reading miss anything the source says?

Line-by-line checks ([`whenwhere.itinerary`](_autosummary/whenwhere.itinerary.html.md#module-whenwhere.itinerary)) say whether each item is right. These say
whether the plan is complete:

- [`check_dated()`](_autosummary/whenwhere.plan.html.md#whenwhere.plan.check_dated): every item has a date, and an inferred or proposed one is confirmed;
- [`check_placed()`](_autosummary/whenwhere.plan.html.md#whenwhere.plan.check_placed): every activity has a place, with coordinates for the distance checks;
- [`check_day_coverage()`](_autosummary/whenwhere.plan.html.md#whenwhere.plan.check_day_coverage): no day of the trip is empty (an empty day often means a heading
  or a date the reader missed); an overnight item is on both its days;
- [`check_source_dates()`](_autosummary/whenwhere.plan.html.md#whenwhere.plan.check_source_dates): every date the source text mentions is carried by some item
  ([`whenwhere.mentions.find_dates()`](_autosummary/whenwhere.mentions.html.md#whenwhere.mentions.find_dates)), so a date the extraction missed comes back as a
  finding instead of a silent gap.

This is the step that makes a missed date cheap upstream: an extractor tuned for precision
can afford to miss, because the miss is caught here. [`validate_plan()`](_autosummary/whenwhere.plan.html.md#whenwhere.plan.validate_plan) runs these with
the line checks.

```pycon
>>> it = {"start": "2028-05-06", "end": "2028-05-08", "items": [
...     {"id": "1", "date": "2028-05-06", "title": "Ferry", "category": "transfer"},
...     {"id": "2", "title": "Harbour walk", "category": "walk",
...      "date": "2028-05-08", "date_source": "inferred", "date_confirmed": False}]}
>>> src = "Ferry on 6 May. Harbour walk the day after the concert. 7 May: vineyard lunch."
>>> [(f.check, f.subject, f.outcome) for f in validate_plan(it, source=src, ref="2026-12-19")
...  if f.outcome != "met"]
[('dated', 'item 2 (Harbour walk)', 'unknown'),
 ('placed', 'item 1 (Ferry)', 'unknown'),
 ('placed', 'item 2 (Harbour walk)', 'unknown'),
 ('day-coverage', '2028-05-07', 'violated'),
 ('source-dates', 'the day after the concert', 'unknown'),
 ('source-dates', '7 May', 'violated')]
```

### Module Attributes

| [`UNCONFIRMED_SOURCES`](_autosummary/whenwhere.plan.html.md#whenwhere.plan.UNCONFIRMED_SOURCES)   | Date sources that need a person's confirmation (see [`whenwhere.completeness`](_autosummary/whenwhere.completeness.html.md#whenwhere.completeness)).   |
|------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`PLAN_CHECKS`](_autosummary/whenwhere.plan.html.md#whenwhere.plan.PLAN_CHECKS)           | The plan-level checks, run after the line checks by [`validate_plan()`](_autosummary/whenwhere.plan.html.md#whenwhere.plan.validate_plan).                                  |

### Functions

| [`check_dated`](_autosummary/whenwhere.plan.html.md#whenwhere.plan.check_dated)(it, \*[, severity])                   | Every item has a date; an inferred or proposed date is `unknown` until confirmed.                                                 |
|----------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------|
| [`check_day_coverage`](_autosummary/whenwhere.plan.html.md#whenwhere.plan.check_day_coverage)(it, \*[, severity, ...])       | Each day of the trip has at least one item; an empty day may be a missed date.                                                    |
| [`check_placed`](_autosummary/whenwhere.plan.html.md#whenwhere.plan.check_placed)(it, \*[, exempt_categories])         | Every activity has a place, and the place has coordinates (else distances go unchecked).                                          |
| [`check_source_dates`](_autosummary/whenwhere.plan.html.md#whenwhere.plan.check_source_dates)(it, \*[, source, locale, ...]) | Every date the `source` text mentions is carried by an item (no `source`: no findings).                                           |
| [`validate_plan`](_autosummary/whenwhere.plan.html.md#whenwhere.plan.validate_plan)(it, \*[, checks])                   | The line checks and the plan-level checks together; `source=` adds the missed-date check against the text the plan was read from. |

### whenwhere.plan.PLAN_CHECKS *= (<function check_dated>, <function check_placed>, <function check_day_coverage>, <function check_source_dates>)*

The plan-level checks, run after the line checks by [`validate_plan()`](_autosummary/whenwhere.plan.html.md#whenwhere.plan.validate_plan).

### whenwhere.plan.UNCONFIRMED_SOURCES *= frozenset({'inferred', 'proposed'})*

Date sources that need a person’s confirmation (see [`whenwhere.completeness`](_autosummary/whenwhere.completeness.html.md#whenwhere.completeness)).

### whenwhere.plan.check_dated(it, `*`, severity='error')

Every item has a date; an inferred or proposed date is `unknown` until confirmed.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Finding`](_autosummary/whenwhere.base.html.md#whenwhere.base.Finding)]

### whenwhere.plan.check_day_coverage(it, `*`, severity='warning', spanning_categories=frozenset({'bus', 'conference', 'cruise', 'drive', 'expedition', 'ferry', 'festival', 'flight', 'retreat', 'safari', 'tour', 'train', 'transfer', 'transit', 'trek'}))

Each day of the trip has at least one item; an empty day may be a missed date.

Travel is also on the day of its `end_date`. A day inside an item of
`spanning_categories` (“day 2 of the cruise”) is `unknown`, and so is the last day of
any longer item, as more may happen on it than the end of a cruise or a check-out. A hotel
does not plan the days between.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Finding`](_autosummary/whenwhere.base.html.md#whenwhere.base.Finding)]

### whenwhere.plan.check_placed(it, `*`, exempt_categories=frozenset({'comment', 'marker', 'note'}))

Every activity has a place, and the place has coordinates (else distances go unchecked).

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Finding`](_autosummary/whenwhere.base.html.md#whenwhere.base.Finding)]

### whenwhere.plan.check_source_dates(it, `*`, source=None, locale=None, min_confidence='low', severity='warning', spanning_categories=frozenset({'bus', 'conference', 'cruise', 'drive', 'expedition', 'ferry', 'festival', 'flight', 'retreat', 'safari', 'tour', 'train', 'transfer', 'transit', 'trek'}))

Every date the `source` text mentions is carried by an item (no `source`: no
findings). A mention no item carries is `violated` (a likely miss); an ambiguous or
relative one is `unknown`, with what it needs, as is a day that may belong to a longer
item (see [`check_day_coverage()`](_autosummary/whenwhere.plan.html.md#whenwhere.plan.check_day_coverage)); one outside the trip is flagged.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Finding`](_autosummary/whenwhere.base.html.md#whenwhere.base.Finding)]

### whenwhere.plan.validate_plan(it, \*, checks=(<function check_within_trip>, <function check_plausible_dates>, <function check_order>, <function check_times>, <function check_opening_hours>, <function check_place_vs_base>, <function check_legs>, <function check_dated>, <function check_placed>, <function check_day_coverage>, <function check_source_dates>), \*\*params)

The line checks and the plan-level checks together; `source=` adds the missed-date
check against the text the plan was read from.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Finding`](_autosummary/whenwhere.base.html.md#whenwhere.base.Finding)]


# _autosummary/whenwhere.reading.html.md

# whenwhere.reading

Reading a date written by a person, settled by the trip it belongs to.

[`read_date()`](_autosummary/whenwhere.reading.html.md#whenwhere.reading.read_date) reads ISO dates, numeric dates (`07/05`, `7.5.`, `7-5-28`), dates
with a month name in English, German, French, Italian, Spanish or Portuguese (“7 May”,
“May 7th”, “7. Mai”, “le 7 mai”, “7 de mayo”), with or without a weekday and a year, and
weekday-only headings (“Tuesday”) anchored to the trip. It never guesses silently: it returns
every reading, the one it chose (or `None`), and the basis of the choice:

- a numeric date is read both ways (day first and month first); the reading inside the trip
  wins; if both fit, nothing is chosen and the caller asks;
- a missing year comes from the trip’s window, which handles a trip across the December to
  January turn; with no window, from the reference date (`whenwhere.resolve_year()`);
- a weekday that disagrees with the date is reported, not corrected;
- “mar” is March or Tuesday (mardi, martedì, martes), as the words around it say.

```pycon
>>> r = read_date("07/05", start="2028-05-03", end="2028-05-12")
>>> r["date"], r["readings"], r["basis"]
(datetime.date(2028, 5, 7), ['2028-05-07', '2028-07-05'], 'the only reading inside the trip')
>>> read_date("Jan 2", start="2028-12-28", end="2029-01-04")["date"]
datetime.date(2029, 1, 2)
>>> r = read_date("Mittwoch, 3. Mai", start="2028-05-01", end="2028-05-09")
>>> r["date"], r["weekday_ok"]
(datetime.date(2028, 5, 3), True)
>>> [str(read_date(t, start="2028-03-01", end="2028-05-31")["date"]) for t in ("Mar 9", "mar. 9 mai")]
['2028-03-09', '2028-05-09']
```

### Module Attributes

| [`MDY_REGIONS`](_autosummary/whenwhere.reading.html.md#whenwhere.reading.MDY_REGIONS)   | Regions that write numeric dates month first (CLDR short date patterns).   |
|----------------------------------------------------------------|----------------------------------------------------------------------------|
| [`COUNTED`](_autosummary/whenwhere.reading.html.md#whenwhere.reading.COUNTED)       | "5 nights", not the label of "Nights: 3" or "Day 2".                       |
| [`LINKING_WORDS`](_autosummary/whenwhere.reading.html.md#whenwhere.reading.LINKING_WORDS) | "7 de mayo", "the 7th of May", "7 d'agosto".                               |

### Functions

| [`date_order`](_autosummary/whenwhere.reading.html.md#whenwhere.reading.date_order)(locale)                                 | How a writer from `locale` orders a numeric date: `"DMY"`, `"MDY"`, `"YMD"`, or None when the locale does not say (no region, or a region that mixes orders).   |
|-----------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`date_tokens`](_autosummary/whenwhere.reading.html.md#whenwhere.reading.date_tokens)(text)                                  | The words and numbers of `text`, as matches (an ordinal ending or a dot included).                                                                              |
| [`listed_days`](_autosummary/whenwhere.reading.html.md#whenwhere.reading.listed_days)(text, toks, pairs, \*[, taken])        | The other days written under the month of each pair: "7, 8 et 9 mai", "May 7-9".                                                                                |
| [`numeric_readings`](_autosummary/whenwhere.reading.html.md#whenwhere.reading.numeric_readings)(text, \*[, order])                | The `(month, day, year or None)` readings of the first numeric date in `text`.                                                                                  |
| [`pair_days`](_autosummary/whenwhere.reading.html.md#whenwhere.reading.pair_days)(text, toks, \*[, taken, far])            | Which month word goes with which day number, as `{month index: day index}` in `toks`.                                                                           |
| [`read_date`](_autosummary/whenwhere.reading.html.md#whenwhere.reading.read_date)(text, \*[, start, end, ref, order, ...]) | Read the date in `text`: `{date, readings, basis, ambiguous, weekday, weekday_ok}`.                                                                             |
| [`weekday_dates`](_autosummary/whenwhere.reading.html.md#whenwhere.reading.weekday_dates)(weekday, \*, start, end)             | The dates in `start`..\`\`end\`\` (inclusive) that fall on `weekday` (0 = Monday).                                                                              |

### whenwhere.reading.COUNTED *= re.compile('[^\\\\S\\\\n\\\\t]\*(?:(nights|nuits|noches|notti|noites|nächte|days|jours|días|dias|giorni|tage|people|persons|guests|adults|pax|pers|personnes|personas|persone|pessoas|personen)|(night|day|person|guest|ad, re.IGNORECASE)*

“5 nights”, not the
label of “Nights: 3” or “Day 2”. Group 1: more than one; 2: one, or an English adjective
(“a 5 night stay”); 3: one, in the other languages.

* **Type:**
  Nights, days or people on the line of the number that counts them

### whenwhere.reading.LINKING_WORDS *= frozenset({'d', 'de', 'del', 'di', 'of', 'the'})*

“7 de mayo”, “the 7th of May”, “7 d’agosto”.

* **Type:**
  Words that link a day and a month

### whenwhere.reading.MDY_REGIONS *= frozenset({'AS', 'FM', 'GU', 'MH', 'MP', 'PH', 'PR', 'PW', 'UM', 'US', 'VI'})*

Regions that write numeric dates month first (CLDR short date patterns). Everything else
is day first, except `YMD_REGIONS`; a region in `MIXED_REGIONS` gives no order.

### whenwhere.reading.date_order(locale)

How a writer from `locale` orders a numeric date: `"DMY"`, `"MDY"`, `"YMD"`,
or None when the locale does not say (no region, or a region that mixes orders).

```pycon
>>> date_order("en-US"), date_order("fr_FR"), date_order("en-GB"), date_order("ja-JP")
('MDY', 'DMY', 'DMY', 'YMD')
>>> date_order("en"), date_order("en-CA"), date_order(None)
(None, None, None)
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str) | [`None`](https://docs.python.org/3/builtins/constants.html#None)

### whenwhere.reading.date_tokens(text)

The words and numbers of `text`, as matches (an ordinal ending or a dot included).

```pycon
>>> [t.group() for t in date_tokens("Sept. 7th, 10:30")]
['Sept.', '7th', '10', '30']
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Match`](https://docs.python.org/3/library/re.html#re.Match)]

### whenwhere.reading.listed_days(text, toks, pairs, `*`, taken=())

The other days written under the month of each pair: “7, 8 et 9 mai”, “May 7-9”.

`{month index: [(day index, sure), ...]}`, for the `pairs` of [`pair_days()`](_autosummary/whenwhere.reading.html.md#whenwhere.reading.pair_days), in
the order of the text. The days go up, and lie on the side of the month where its own
day is. A range gives its two ends, as they are what is written. Not `sure`: a day that
the words around it may explain otherwise (“May 7 and 8 friends”, “Porto 5 - 7 May”).

```pycon
>>> def listed(text):
...     toks = date_tokens(text)
...     found = listed_days(text, toks, pair_days(text, toks))
...     return [toks[j].group() for days in found.values() for j, _ in days]
>>> listed("7, 8 et 9 mai"), listed("May 7-9"), listed("Room 5 - 7 May")
(['7', '8'], ['9'], [])
```

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`int`](https://docs.python.org/3/builtins/functions.html#int), [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`int`](https://docs.python.org/3/builtins/functions.html#int), [`bool`](https://docs.python.org/3/builtins/functions.html#bool)]]]

### whenwhere.reading.numeric_readings(text, `*`, order=None)

The `(month, day, year or None)` readings of the first numeric date in `text`.

`order` is `"DMY"`, `"MDY"` or `None` (both).

```pycon
>>> numeric_readings("07/05"), numeric_readings("25.12.28"), numeric_readings("7/7")
([(5, 7, None), (7, 5, None)], [(12, 25, 2028)], [(7, 7, None)])
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`int`](https://docs.python.org/3/builtins/functions.html#int), [`int`](https://docs.python.org/3/builtins/functions.html#int), [`int`](https://docs.python.org/3/builtins/functions.html#int) | [`None`](https://docs.python.org/3/builtins/constants.html#None)]]

### whenwhere.reading.pair_days(text, toks, `*`, taken=(), far=False)

Which month word goes with which day number, as `{month index: day index}` in `toks`.

Each number serves one month. Days written as one date with their month (“7 May”, “May
7”, “7 de mayo”) are paired first; then those that are followed by what they may count
(“May 7 guests arrive”); then those with something in between (“May, 7”) or that seem to
be something else (“10:30 May”); then, with `far`, those with any one word in between. A token that starts at a position in `taken` is left out.

```pycon
>>> def pairs(text):
...     toks = date_tokens(text)
...     return [(toks[i].group(), toks[j].group()) for i, j in pair_days(text, toks).items()]
>>> pairs("May 30 - June 2"), pairs("at 10:30 May 8"), pairs("mar. 7 mai")
([('May', '30'), ('June', '2')], [('May', '8')], [('mai', '7')])
```

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`int`](https://docs.python.org/3/builtins/functions.html#int), [`int`](https://docs.python.org/3/builtins/functions.html#int)]

### whenwhere.reading.read_date(text, `*`, start=None, end=None, ref=None, order=None, locale=None, after=None)

Read the date in `text`: `{date, readings, basis, ambiguous, weekday, weekday_ok}`.

`start`/`end` is the trip’s window, which settles numeric readings and missing years;
`order` forces `"DMY"` or `"MDY"`; `locale` (the writer’s: `"en-US"`,
`"fr-FR"`) only breaks a tie the trip cannot settle, and the basis says so; `after` anchors a weekday-only text to the
first such weekday after that date (the day before it in the itinerary).

```pycon
>>> read_date("05/07", start="2028-05-01", end="2028-07-31")["basis"]
'both readings fall inside the trip: ask'
>>> r = read_date("05/07", start="2028-05-01", end="2028-07-31", locale="fr-FR")
>>> r["date"], r["basis"]
(datetime.date(2028, 7, 5), "both readings fall inside the trip: day first, the writer's locale (fr-FR)")
>>> read_date("le 14 juillet 2028")["date"]
datetime.date(2028, 7, 14)
>>> r = read_date("Friday", start="2028-05-01", end="2028-05-14", after="2028-05-06")
>>> r["date"], r["basis"]
(datetime.date(2028, 5, 12), 'the first Friday after 2028-05-06')
>>> read_date("Monday 4 May 2028")["weekday_ok"]
False
>>> read_date("free day")["date"] is None
True
```

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

### whenwhere.reading.weekday_dates(weekday, `*`, start, end)

The dates in `start`..\`\`end\`\` (inclusive) that fall on `weekday` (0 = Monday).

```pycon
>>> weekday_dates(1, start="2028-05-01", end="2028-05-14")
[datetime.date(2028, 5, 2), datetime.date(2028, 5, 9)]
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`date`](https://docs.python.org/3/library/datetime.html#datetime.date)]


# _autosummary/whenwhere.words.html.md

# whenwhere.words

Month and weekday names in several languages, as numbers.

[`month_number()`](_autosummary/whenwhere.words.html.md#whenwhere.words.month_number) and [`weekday_number()`](_autosummary/whenwhere.words.html.md#whenwhere.words.weekday_number) read full names and the usual abbreviations
(with or without a final dot) in English, German, French, Italian, Spanish and Portuguese,
ignoring case and accents. A word that means two different things across the supported
languages is not guessed: it returns `None` (see [`ambiguous_words()`](_autosummary/whenwhere.words.html.md#whenwhere.words.ambiguous_words)). One that is a
month in some languages and a weekday in others (“mar”: March, or the short form of mardi,
martedì, martes) is in both tables, and only the words around it settle which it is
([`MONTH_OR_WEEKDAY`](_autosummary/whenwhere.words.html.md#whenwhere.words.MONTH_OR_WEEKDAY)).

```pycon
>>> month_number("März"), month_number("août"), month_number("Sept."), month_number("dic")
(3, 8, 9, 12)
>>> weekday_number("Donnerstag"), weekday_number("mercredi"), weekday_number("sáb.")
(3, 2, 5)
>>> month_number("Marigold") is None
True
```

### Module Attributes

| [`MONTHS`](_autosummary/whenwhere.words.html.md#whenwhere.words.MONTHS)           | full name, then abbreviations.                                               |
|-------------------------------------------------------------------|------------------------------------------------------------------------------|
| [`WEEKDAYS`](_autosummary/whenwhere.words.html.md#whenwhere.words.WEEKDAYS)         | too many are ordinary words ("do", "so", "mi").                              |
| [`MONTH_OR_WEEKDAY`](_autosummary/whenwhere.words.html.md#whenwhere.words.MONTH_OR_WEEKDAY) | Normalized words that name a month in one language and a weekday in another. |

### Functions

| [`ambiguous_words`](_autosummary/whenwhere.words.html.md#whenwhere.words.ambiguous_words)()                     | Words that mean different months, or different weekdays, across the languages.    |
|----------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------|
| [`month_number`](_autosummary/whenwhere.words.html.md#whenwhere.words.month_number)(word, \*[, languages])   | The month (1-12) a name or abbreviation means, or None when unknown or ambiguous. |
| [`month_words`](_autosummary/whenwhere.words.html.md#whenwhere.words.month_words)()                         | Every normalized month word, longest first (for building a regex).                |
| [`normalize`](_autosummary/whenwhere.words.html.md#whenwhere.words.normalize)(word)                       | Lowercase, accents stripped, a final dot dropped: the key names are looked up by. |
| [`weekday_number`](_autosummary/whenwhere.words.html.md#whenwhere.words.weekday_number)(word, \*[, languages]) | The weekday (0 = Monday) a name or abbreviation means, or None.                   |
| [`weekday_words`](_autosummary/whenwhere.words.html.md#whenwhere.words.weekday_words)()                       | Every normalized weekday word, longest first.                                     |

### whenwhere.words.MONTHS *: [dict](https://docs.python.org/3/builtins/stdtypes.html#dict)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), ...], ...]]* *= {'de': (('januar', 'jan', 'jänner', 'jän'), ('februar', 'feb'), ('märz', 'mär', 'mrz'), ('april', 'apr'), ('mai',), ('juni', 'jun'), ('juli', 'jul'), ('august', 'aug'), ('september', 'sep', 'sept'), ('oktober', 'okt'), ('november', 'nov'), ('dezember', 'dez')), 'en': (('january', 'jan'), ('february', 'feb'), ('march', 'mar'), ('april', 'apr'), ('may',), ('june', 'jun'), ('july', 'jul'), ('august', 'aug'), ('september', 'sep', 'sept'), ('october', 'oct'), ('november', 'nov'), ('december', 'dec')), 'es': (('enero', 'ene'), ('febrero', 'feb'), ('marzo', 'mar'), ('abril', 'abr'), ('mayo', 'may'), ('junio', 'jun'), ('julio', 'jul'), ('agosto', 'ago'), ('septiembre', 'setiembre', 'sep', 'sept'), ('octubre', 'oct'), ('noviembre', 'nov'), ('diciembre', 'dic')), 'fr': (('janvier', 'janv'), ('février', 'févr', 'fév'), ('mars',), ('avril', 'avr'), ('mai',), ('juin',), ('juillet', 'juil'), ('août',), ('septembre', 'sept'), ('octobre', 'oct'), ('novembre', 'nov'), ('décembre', 'déc')), 'it': (('gennaio', 'gen'), ('febbraio', 'feb'), ('marzo', 'mar'), ('aprile', 'apr'), ('maggio', 'mag'), ('giugno', 'giu'), ('luglio', 'lug'), ('agosto', 'ago'), ('settembre', 'set'), ('ottobre', 'ott'), ('novembre', 'nov'), ('dicembre', 'dic')), 'pt': (('janeiro', 'jan'), ('fevereiro', 'fev'), ('março', 'mar'), ('abril', 'abr'), ('maio', 'mai'), ('junho', 'jun'), ('julho', 'jul'), ('agosto', 'ago'), ('setembro', 'set'), ('outubro', 'out'), ('novembro', 'nov'), ('dezembro', 'dez'))}*

full name, then abbreviations.

* **Type:**
  Month names per language, January first. Each entry

### whenwhere.words.MONTH_OR_WEEKDAY *= frozenset({'mar'})*

Normalized words that name a month in one language and a weekday in another.

### whenwhere.words.WEEKDAYS *: [dict](https://docs.python.org/3/builtins/stdtypes.html#dict)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), ...], ...]]* *= {'de': (('montag',), ('dienstag',), ('mittwoch',), ('donnerstag',), ('freitag',), ('samstag', 'sonnabend'), ('sonntag',)), 'en': (('monday', 'mon'), ('tuesday', 'tue', 'tues'), ('wednesday', 'wed'), ('thursday', 'thu', 'thur', 'thurs'), ('friday', 'fri'), ('saturday', 'sat'), ('sunday', 'sun')), 'es': (('lunes', 'lun'), ('martes', 'mar'), ('miércoles', 'mié'), ('jueves', 'jue'), ('viernes', 'vie'), ('sábado', 'sáb'), ('domingo', 'dom')), 'fr': (('lundi', 'lun'), ('mardi', 'mar'), ('mercredi', 'mer'), ('jeudi', 'jeu'), ('vendredi', 'ven'), ('samedi', 'sam'), ('dimanche', 'dim')), 'it': (('lunedì', 'lun'), ('martedì', 'mar'), ('mercoledì', 'mer'), ('giovedì', 'gio'), ('venerdì', 'ven'), ('sabato', 'sab'), ('domenica', 'dom')), 'pt': (('segunda-feira', 'segunda', 'seg'), ('terça-feira', 'terça', 'ter'), ('quarta-feira', 'quarta', 'qua'), ('quinta-feira', 'quinta', 'qui'), ('sexta-feira', 'sexta', 'sex'), ('sábado', 'sáb'), ('domingo', 'dom'))}*

too
many are ordinary words (“do”, “so”, “mi”).

* **Type:**
  Weekday names per language, Monday first. Two-letter abbreviations are left out

### whenwhere.words.ambiguous_words()

Words that mean different months, or different weekdays, across the languages.

```pycon
>>> ambiguous_words()["months"] == set()
True
```

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`set`](https://docs.python.org/3/builtins/stdtypes.html#set)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]]

### whenwhere.words.month_number(word, `*`, languages=None)

The month (1-12) a name or abbreviation means, or None when unknown or ambiguous.

```pycon
>>> month_number("ottobre"), month_number("Dez."), month_number("mayo")
(10, 12, 5)
```

* **Return type:**
  [`int`](https://docs.python.org/3/builtins/functions.html#int) | [`None`](https://docs.python.org/3/builtins/constants.html#None)

### whenwhere.words.month_words()

Every normalized month word, longest first (for building a regex).

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### whenwhere.words.normalize(word)

Lowercase, accents stripped, a final dot dropped: the key names are looked up by.

```pycon
>>> normalize(" Févr. "), normalize("MÄRZ")
('fevr', 'marz')
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### whenwhere.words.weekday_number(word, `*`, languages=None)

The weekday (0 = Monday) a name or abbreviation means, or None.

```pycon
>>> weekday_number("Tues"), weekday_number("domingo"), weekday_number("quinta-feira")
(1, 6, 3)
```

* **Return type:**
  [`int`](https://docs.python.org/3/builtins/functions.html#int) | [`None`](https://docs.python.org/3/builtins/constants.html#None)

### whenwhere.words.weekday_words()

Every normalized weekday word, longest first.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]


# about-this-build.html.md

# About this build

This documentation was built on **2026-12-29 20:34 UTC** from commit 09514bc on branch master, for **whenwhere 0.0.12** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.0.12) is ahead of the latest release on PyPI (0.0.11): these docs describe unreleased code.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 09514bce5432bdd1a01d1d2891fdcbf44287f0da |
| Branch              | master                                   |
| Tags at this commit | 0.0.12                                   |
| Working tree        | clean                                    |
| Remote              | https://github.com/thorwhalen/whenwhere  |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | thorwhalen/whenwhere                                                          |
| Run          | 52608001939                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | 97d270e599c36566668ed6d1187fea69358b9ff8 (in the history of the built commit) |

## Tools

|          |         |
|----------|---------|
| epythet  | 0.2.36  |
| Sphinx   | 9.1.1   |
| docutils | 0.22.4  |
| Python   | 3.12.16 |

## Configuration as resolved

|               |                                         |
|---------------|-----------------------------------------|
| theme         | auto (Sphinx theme pydata_sphinx_theme) |
| accent        | #684192                                 |
| api_generator | autosummary                             |
| ignore        | tests/, scrap/, examples/               |
| agent_outputs | true                                    |
| aggregates    | md                                      |
| ai_artifacts  | true                                    |

## Package on PyPI

Latest release: 0.0.11, older than the documented version (0.0.12).

## Reproduce

```bash
git clone https://github.com/thorwhalen/whenwhere && cd whenwhere
git checkout 09514bce5432bdd1a01d1d2891fdcbf44287f0da
pip install "epythet==0.2.36"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).



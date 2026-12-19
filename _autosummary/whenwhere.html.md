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

| [`base`](whenwhere.base.html.md#module-whenwhere.base)                    | The one record every check returns: a `Finding`.                                                                                                               |
|------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`completeness`](whenwhere.completeness.html.md#whenwhere.completeness)(findings) | The share of items whose date was read or confirmed (1.0 with no items).                                                                                       |
| [`dates`](whenwhere.dates.html.md#module-whenwhere.dates)                  | Dates: half-open intervals, Allen's relations, and the date checks.                                                                                            |
| [`forms`](whenwhere.forms.html.md#module-whenwhere.forms)                  | Turning a matched heading form into what the heading says.                                                                                                     |
| [`geo`](whenwhere.geo.html.md#module-whenwhere.geo)                      | Places and distances, and travel time by mode.                                                                                                                 |
| [`headings`](whenwhere.headings.html.md#module-whenwhere.headings)            | Reading day headings in itinerary drafts: "Day 3", "Days 2-3: Hill country", "Tuesday, 14 March", "Mar 9-11", "2028-10-06".                                    |
| [`hours`](whenwhere.hours.html.md#module-whenwhere.hours)                  | Times of day: plausible hours for a kind of activity, and opening hours.                                                                                       |
| [`itinerary`](whenwhere.itinerary.html.md#module-whenwhere.itinerary)          | Itinerary feasibility: run the date, time, place and travel checks over a whole trip.                                                                          |
| [`mentions`](whenwhere.mentions.html.md#module-whenwhere.mentions)            | Find every date mention in a text, with its span, kind and confidence.                                                                                         |
| [`places`](whenwhere.places.html.md#module-whenwhere.places)                | Place names: one place under its local and English names, and the airports that serve it.                                                                      |
| [`plan`](whenwhere.plan.html.md#module-whenwhere.plan)                    | Plan-level validation: over the whole itinerary, are the dates and places all present, clear and confirmed, and did the reading miss anything the source says? |
| [`reading`](whenwhere.reading.html.md#module-whenwhere.reading)              | Reading a date written by a person, settled by the trip it belongs to.                                                                                         |
| [`words`](whenwhere.words.html.md#module-whenwhere.words)                  | Month and weekday names in several languages, as numbers.                                                                                                      |

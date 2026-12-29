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

[`validate()`](#whenwhere.itinerary.validate) runs every check in [`DFLT_CHECKS`](#whenwhere.itinerary.DFLT_CHECKS) and returns their findings. Each
check is a plain function `(itinerary, **params) -> list[Finding]`: pass `checks=` to
choose them, and keyword arguments to tune them (a check takes the parameters it names and
ignores the rest). Items whose category is in `exempt_categories` (markers, comments,
notes) are skipped by the time and place checks, so a note that only marks a moment is not
mistaken for an activity.

A date, a time or a mode that cannot be read (“9am”, “7 Oct”, “metro”) does not stop the
others: each check that needed it says `unknown` for that item or leg, and [`validate()`](#whenwhere.itinerary.validate)
names each field that a chosen check needed once, as a violation of `fields`.

### Module Attributes

| [`DFLT_EXEMPT_CATEGORIES`](#whenwhere.itinerary.DFLT_EXEMPT_CATEGORIES)   | no time or place checks.                                                                                     |
|---------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------|
| [`DFLT_TRANSIT_CATEGORIES`](#whenwhere.itinerary.DFLT_TRANSIT_CATEGORIES)  | they may be far from the day's base.                                                                         |
| [`DFLT_SPANNING_CATEGORIES`](#whenwhere.itinerary.DFLT_SPANNING_CATEGORIES) | Categories of an item that fills the days from its `date` to its `end_date`.                                 |
| [`DFLT_MAX_DAY_RADIUS_KM`](#whenwhere.itinerary.DFLT_MAX_DAY_RADIUS_KM)   | How far from the day's base an activity may be before it looks like the wrong day.                           |
| [`DFLT_WALK_KM`](#whenwhere.itinerary.DFLT_WALK_KM)             | Below this distance a leg with no stated mode is assumed walked; above, driven.                              |
| [`DFLT_CHECKS`](#whenwhere.itinerary.DFLT_CHECKS)              | The checks [`validate()`](#whenwhere.itinerary.validate) runs by default, by name for the CLI. |

### Functions

| [`check_legs`](#whenwhere.itinerary.check_legs)(it, \*[, router, modes, walk_km, ...])   | Consecutive timed items leave enough time to travel between them by the stated mode.   |
|------------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------|
| [`check_opening_hours`](#whenwhere.itinerary.check_opening_hours)(it, \*[, hours_parser, ...])    | Each item with known opening hours is visited while the place is open.                 |
| [`check_order`](#whenwhere.itinerary.check_order)(it, \*[, severity])                     | Each item ends after it starts, and timed items of a day do not overlap.               |
| [`check_place_vs_base`](#whenwhere.itinerary.check_place_vs_base)(it, \*[, max_km, ...])          | Each activity is near where the itinerary has the traveller that day.                  |
| [`check_plausible_dates`](#whenwhere.itinerary.check_plausible_dates)(it, \*[, ref, ...])           | The trip's own dates are not typos (a wrong year, a wrong century).                    |
| [`check_times`](#whenwhere.itinerary.check_times)(it, \*[, windows, exempt_categories])   | Each item's start time is plausible for its category (no museum at 02:00).             |
| [`check_within_trip`](#whenwhere.itinerary.check_within_trip)(it, \*[, severity])               | Every dated item falls on one of the trip's days.                                      |
| [`validate`](#whenwhere.itinerary.validate)(it, \*[, checks])                          | Run `checks` over itinerary `it`; each check receives the `params` it names.           |

### whenwhere.itinerary.DFLT_CHECKS *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[Callable](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[..., [list](https://docs.python.org/3/builtins/stdtypes.html#list)[[Finding](whenwhere.base.html.md#whenwhere.base.Finding)]], ...]* *= (<function check_within_trip>, <function check_plausible_dates>, <function check_order>, <function check_times>, <function check_opening_hours>, <function check_place_vs_base>, <function check_legs>)*

The checks [`validate()`](#whenwhere.itinerary.validate) runs by default, by name for the CLI.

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
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Finding`](whenwhere.base.html.md#whenwhere.base.Finding)]

### whenwhere.itinerary.check_opening_hours(it, `*`, hours_parser=None, closed_on=None, default_visit_min=60, exempt_categories=frozenset({'comment', 'marker', 'note'}))

Each item with known opening hours is visited while the place is open.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Finding`](whenwhere.base.html.md#whenwhere.base.Finding)]

### whenwhere.itinerary.check_order(it, `*`, severity='error')

Each item ends after it starts, and timed items of a day do not overlap.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Finding`](whenwhere.base.html.md#whenwhere.base.Finding)]

### whenwhere.itinerary.check_place_vs_base(it, `*`, max_km=120.0, exempt_categories=frozenset({'comment', 'marker', 'note'}), transit_categories=frozenset({'bus', 'car', 'drive', 'ferry', 'flight', 'train', 'transfer', 'transit'}), severity='error')

Each activity is near where the itinerary has the traveller that day.

Compares an item’s place with its day’s `base` (by distance when both have
coordinates, by `region` when both name one). Transit items are skipped, and so is a
day with transit on it (the traveller is moving, so two regions are expected).

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Finding`](whenwhere.base.html.md#whenwhere.base.Finding)]

### whenwhere.itinerary.check_plausible_dates(it, `*`, ref=None, max_past=datetime.timedelta(days=9125), max_future=datetime.timedelta(days=1095))

The trip’s own dates are not typos (a wrong year, a wrong century).

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Finding`](whenwhere.base.html.md#whenwhere.base.Finding)]

### whenwhere.itinerary.check_times(it, `*`, windows={'activity': '07:00-22:00', 'bar': '16:00-03:00', 'breakfast': '06:00-11:00', 'check-in': '12:00-23:59', 'check-out': '05:00-12:00', 'dinner': '17:00-23:30', 'flight': '00:00-24:00', 'lunch': '11:00-15:30', 'meal': '06:00-23:59', 'museum': '09:00-19:00', 'shop': '08:00-21:00', 'show': '10:00-23:59', 'sight': '07:00-21:00', 'tour': '07:00-21:00', 'train': '04:00-01:00', 'transfer': '00:00-24:00'}, exempt_categories=frozenset({'comment', 'marker', 'note'}))

Each item’s start time is plausible for its category (no museum at 02:00).

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Finding`](whenwhere.base.html.md#whenwhere.base.Finding)]

### whenwhere.itinerary.check_within_trip(it, `*`, severity='error')

Every dated item falls on one of the trip’s days.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Finding`](whenwhere.base.html.md#whenwhere.base.Finding)]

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
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Finding`](whenwhere.base.html.md#whenwhere.base.Finding)]

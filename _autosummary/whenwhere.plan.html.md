# whenwhere.plan

Plan-level validation: over the whole itinerary, are the dates and places all present,
clear and confirmed, and did the reading miss anything the source says?

Line-by-line checks ([`whenwhere.itinerary`](whenwhere.itinerary.html.md#module-whenwhere.itinerary)) say whether each item is right. These say
whether the plan is complete:

- [`check_dated()`](#whenwhere.plan.check_dated): every item has a date, and an inferred or proposed one is confirmed;
- [`check_placed()`](#whenwhere.plan.check_placed): every activity has a place, with coordinates for the distance checks;
- [`check_day_coverage()`](#whenwhere.plan.check_day_coverage): no day of the trip is empty (an empty day often means a heading
  or a date the reader missed); an overnight item is on both its days;
- [`check_source_dates()`](#whenwhere.plan.check_source_dates): every date the source text mentions is carried by some item
  ([`whenwhere.mentions.find_dates()`](whenwhere.mentions.html.md#whenwhere.mentions.find_dates)), so a date the extraction missed comes back as a
  finding instead of a silent gap.

This is the step that makes a missed date cheap upstream: an extractor tuned for precision
can afford to miss, because the miss is caught here. [`validate_plan()`](#whenwhere.plan.validate_plan) runs these with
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

| [`UNCONFIRMED_SOURCES`](#whenwhere.plan.UNCONFIRMED_SOURCES)   | Date sources that need a person's confirmation (see [`whenwhere.completeness`](whenwhere.completeness.html.md#whenwhere.completeness)).   |
|------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`PLAN_CHECKS`](#whenwhere.plan.PLAN_CHECKS)           | The plan-level checks, run after the line checks by [`validate_plan()`](#whenwhere.plan.validate_plan).                                  |

### Functions

| [`check_dated`](#whenwhere.plan.check_dated)(it, \*[, severity])                   | Every item has a date; an inferred or proposed date is `unknown` until confirmed.                                                 |
|----------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------|
| [`check_day_coverage`](#whenwhere.plan.check_day_coverage)(it, \*[, severity, ...])       | Each day of the trip has at least one item; an empty day may be a missed date.                                                    |
| [`check_placed`](#whenwhere.plan.check_placed)(it, \*[, exempt_categories])         | Every activity has a place, and the place has coordinates (else distances go unchecked).                                          |
| [`check_source_dates`](#whenwhere.plan.check_source_dates)(it, \*[, source, locale, ...]) | Every date the `source` text mentions is carried by an item (no `source`: no findings).                                           |
| [`validate_plan`](#whenwhere.plan.validate_plan)(it, \*[, checks])                   | The line checks and the plan-level checks together; `source=` adds the missed-date check against the text the plan was read from. |

### whenwhere.plan.PLAN_CHECKS *= (<function check_dated>, <function check_placed>, <function check_day_coverage>, <function check_source_dates>)*

The plan-level checks, run after the line checks by [`validate_plan()`](#whenwhere.plan.validate_plan).

### whenwhere.plan.UNCONFIRMED_SOURCES *= frozenset({'inferred', 'proposed'})*

Date sources that need a person’s confirmation (see [`whenwhere.completeness`](whenwhere.completeness.html.md#whenwhere.completeness)).

### whenwhere.plan.check_dated(it, `*`, severity='error')

Every item has a date; an inferred or proposed date is `unknown` until confirmed.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Finding`](whenwhere.base.html.md#whenwhere.base.Finding)]

### whenwhere.plan.check_day_coverage(it, `*`, severity='warning', spanning_categories=frozenset({'bus', 'conference', 'cruise', 'drive', 'expedition', 'ferry', 'festival', 'flight', 'retreat', 'safari', 'tour', 'train', 'transfer', 'transit', 'trek'}))

Each day of the trip has at least one item; an empty day may be a missed date.

Travel is also on the day of its `end_date`. A day inside an item of
`spanning_categories` (“day 2 of the cruise”) is `unknown`, and so is the last day of
any longer item, as more may happen on it than the end of a cruise or a check-out. A hotel
does not plan the days between.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Finding`](whenwhere.base.html.md#whenwhere.base.Finding)]

### whenwhere.plan.check_placed(it, `*`, exempt_categories=frozenset({'comment', 'marker', 'note'}))

Every activity has a place, and the place has coordinates (else distances go unchecked).

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Finding`](whenwhere.base.html.md#whenwhere.base.Finding)]

### whenwhere.plan.check_source_dates(it, `*`, source=None, locale=None, min_confidence='low', severity='warning', spanning_categories=frozenset({'bus', 'conference', 'cruise', 'drive', 'expedition', 'ferry', 'festival', 'flight', 'retreat', 'safari', 'tour', 'train', 'transfer', 'transit', 'trek'}))

Every date the `source` text mentions is carried by an item (no `source`: no
findings). A mention no item carries is `violated` (a likely miss); an ambiguous or
relative one is `unknown`, with what it needs, as is a day that may belong to a longer
item (see [`check_day_coverage()`](#whenwhere.plan.check_day_coverage)); one outside the trip is flagged.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Finding`](whenwhere.base.html.md#whenwhere.base.Finding)]

### whenwhere.plan.validate_plan(it, \*, checks=(<function check_within_trip>, <function check_plausible_dates>, <function check_order>, <function check_times>, <function check_opening_hours>, <function check_place_vs_base>, <function check_legs>, <function check_dated>, <function check_placed>, <function check_day_coverage>, <function check_source_dates>), \*\*params)

The line checks and the plan-level checks together; `source=` adds the missed-date
check against the text the plan was read from.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Finding`](whenwhere.base.html.md#whenwhere.base.Finding)]

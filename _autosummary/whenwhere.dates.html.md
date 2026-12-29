# whenwhere.dates

Dates: half-open intervals, Allen’s relations, and the date checks.

Conventions (the temporal-reasoning skill states them for agents):

- A span of days written `start` to `end` (both inclusive, as people write trips) is the
  half-open interval `[start, end + 1 day)`. Half-open intervals tile without overlaps or
  gaps, so “the day after the trip” is exactly `end + 1`.
- Comparisons return a margin, not a bare bool: [`within_trip()`](#whenwhere.dates.within_trip) says how many days inside
  (positive) or outside (negative) the trip a date sits.
- Never guess a year silently: [`resolve_year()`](#whenwhere.dates.resolve_year) returns the candidate *and* whether it
  had to choose.

Reading day headings in drafts lives in [`whenwhere.headings`](whenwhere.headings.html.md#module-whenwhere.headings).

### Module Attributes

| [`DFLT_MAX_PAST`](#whenwhere.dates.DFLT_MAX_PAST)   | How far from the reference date a date may sit before it looks like a typo.   |
|------------------------------------------------------------------|-------------------------------------------------------------------------------|

### Functions

| [`allen`](#whenwhere.dates.allen)(a, b)                                       | Allen's relation of half-open interval `a` to `b` (any comparable endpoints).   |
|----------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------|
| [`as_date`](#whenwhere.dates.as_date)(x)                                        | A `date` from a `date`, a `datetime` or an ISO string.                          |
| [`day_span`](#whenwhere.dates.day_span)(start, end)                              | The half-open interval of the days `start` to `end` inclusive.                  |
| [`plausible_date`](#whenwhere.dates.plausible_date)(date, \*[, ref, max_past, ...])    | Is `date` within a plausible window around `ref` (default: today)?              |
| [`resolve_year`](#whenwhere.dates.resolve_year)(month, day, \*, ref[, prefer])       | The date of `month`/`day` nearest `ref`, and whether a choice had to be made.   |
| [`within_trip`](#whenwhere.dates.within_trip)(date, start, end, \*[, subject, ...]) | Is `date` one of the trip's days (`start` to `end`, inclusive)?                 |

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
  [`Finding`](whenwhere.base.html.md#whenwhere.base.Finding)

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
  [`Finding`](whenwhere.base.html.md#whenwhere.base.Finding)

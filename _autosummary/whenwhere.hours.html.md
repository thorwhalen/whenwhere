# whenwhere.hours

Times of day: plausible hours for a kind of activity, and opening hours.

Two different questions, kept apart:

- [`plausible_time()`](#whenwhere.hours.plausible_time): is 02:00 a plausible time to *visit a museum* at all? Answered from
  a table of windows per activity category ([`DFLT_WINDOWS`](#whenwhere.hours.DFLT_WINDOWS)), which a caller replaces or
  extends: the table is a default, not the truth about any one place.
- [`open_at()`](#whenwhere.hours.open_at) / [`open_during()`](#whenwhere.hours.open_during): is *this* place open then? Answered from its opening
  hours in the OpenStreetMap `opening_hours` syntax (“Mo-Fr 09:00-17:00; Sa 10:00-14:00”).
  The built-in parser ([`parse_opening_hours()`](#whenwhere.hours.parse_opening_hours)) reads a common subset and says
  `unknown` on anything else; pass `parser=` to use a full implementation.

Times are minutes since midnight internally; a window that crosses midnight (“22:00-02:00”)
ends after 1440.

### Module Attributes

| [`DFLT_WINDOWS`](#whenwhere.hours.DFLT_WINDOWS)   | Plausible local-time windows per activity category, as `"HH:MM-HH:MM"`.   |
|-----------------------------------------------------------------|---------------------------------------------------------------------------|

### Functions

| [`as_minutes`](#whenwhere.hours.as_minutes)(t)                                     | Minutes since midnight from `"HH:MM"`, a `time` or a `datetime`.              |
|----------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------|
| [`open_at`](#whenwhere.hours.open_at)(when, opening_hours, \*[, parser, ...])   | Is a place with `opening_hours` open at local time `when`?                    |
| [`open_during`](#whenwhere.hours.open_during)(start, end, opening_hours, \*[, ...]) | Is the place open for the whole visit `start` to `end` (same opening window)? |
| [`parse_opening_hours`](#whenwhere.hours.parse_opening_hours)(spec)                         | A common subset of OpenStreetMap `opening_hours`, as windows per weekday.     |
| [`parse_window`](#whenwhere.hours.parse_window)(window)                              | `"HH:MM-HH:MM"` as minutes; an end at or before the start crosses midnight.   |
| [`plausible_time`](#whenwhere.hours.plausible_time)(t, category, \*[, windows, ...])   | Is local time `t` plausible for an activity of `category`?                    |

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
  [`Finding`](whenwhere.base.html.md#whenwhere.base.Finding)

### whenwhere.hours.open_during(start, end, opening_hours, \*, parser=<function parse_opening_hours>, closed_on=None, subject='', severity='error')

Is the place open for the whole visit `start` to `end` (same opening window)?

```pycon
>>> d = dt.datetime
>>> open_during(d(2028, 10, 6, 16, 0), d(2028, 10, 6, 18, 0), "Mo-Fr 09:00-17:00").message
'the visit ends 60 minutes after closing (17:00)'
```

* **Return type:**
  [`Finding`](whenwhere.base.html.md#whenwhere.base.Finding)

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
  [`Finding`](whenwhere.base.html.md#whenwhere.base.Finding)

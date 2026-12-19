# whenwhere.forms

Turning a matched heading form into what the heading says.

Patterns for day headings can be kept as data (a rule per form, with a plain-words
description and examples, such as `opsward.datarules.PatternRule`), so the patterns change
without touching code. A rule’s pattern names what it found with named groups; this module
reads those groups into the same answer [`whenwhere.headings.day_heading()`](whenwhere.headings.html.md#whenwhere.headings.day_heading) gives:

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

| [`heading_from_groups`](#whenwhere.forms.heading_from_groups)(groups, \*[, month_of])   | What a heading says, from a matched form's named groups, or None if it names no real day.   |
|------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------|

### whenwhere.forms.heading_from_groups(groups, `*`, month_of=None)

What a heading says, from a matched form’s named groups, or None if it names no real day.

The answer has the shape of [`whenwhere.headings.day_heading()`](whenwhere.headings.html.md#whenwhere.headings.day_heading)’s: `{"day",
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

# whenwhere.reading

Reading a date written by a person, settled by the trip it belongs to.

[`read_date()`](#whenwhere.reading.read_date) reads ISO dates, numeric dates (`07/05`, `7.5.`, `7-5-28`), dates
with a month name in English, German, French, Italian, Spanish or Portuguese (“7 May”,
“May 7th”, “7. Mai”, “le 7 mai”, “7 de mayo”), with or without a weekday and a year, and
weekday-only headings (“Tuesday”) anchored to the trip. It never guesses silently: it returns
every reading, the one it chose (or `None`), and the basis of the choice:

- a numeric date is read both ways (day first and month first); the reading inside the trip
  wins; if both fit, nothing is chosen and the caller asks;
- a missing year comes from the trip’s window, which handles a trip across the December to
  January turn; with no window, from the reference date (`whenwhere.resolve_year()`);
- a weekday that disagrees with the date is reported, not corrected.

```pycon
>>> r = read_date("07/05", start="2028-05-03", end="2028-05-12")
>>> r["date"], r["readings"], r["basis"]
(datetime.date(2028, 5, 7), ['2028-05-07', '2028-07-05'], 'the only reading inside the trip')
>>> read_date("Jan 2", start="2028-12-28", end="2029-01-04")["date"]
datetime.date(2029, 1, 2)
>>> r = read_date("Mittwoch, 3. Mai", start="2028-05-01", end="2028-05-09")
>>> r["date"], r["weekday_ok"]
(datetime.date(2028, 5, 3), True)
```

### Functions

| [`numeric_readings`](#whenwhere.reading.numeric_readings)(text, \*[, order])                | The `(month, day, year or None)` readings of the first numeric date in `text`.      |
|-----------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------|
| [`read_date`](#whenwhere.reading.read_date)(text, \*[, start, end, ref, order, ...]) | Read the date in `text`: `{date, readings, basis, ambiguous, weekday, weekday_ok}`. |
| [`weekday_dates`](#whenwhere.reading.weekday_dates)(weekday, \*, start, end)             | The dates in `start`..\`\`end\`\` (inclusive) that fall on `weekday` (0 = Monday).  |

### whenwhere.reading.numeric_readings(text, `*`, order=None)

The `(month, day, year or None)` readings of the first numeric date in `text`.

`order` is `"DMY"`, `"MDY"` or `None` (both).

```pycon
>>> numeric_readings("07/05"), numeric_readings("25.12.28"), numeric_readings("7/7")
([(5, 7, None), (7, 5, None)], [(12, 25, 2028)], [(7, 7, None)])
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`int`](https://docs.python.org/3/builtins/functions.html#int), [`int`](https://docs.python.org/3/builtins/functions.html#int), [`int`](https://docs.python.org/3/builtins/functions.html#int) | [`None`](https://docs.python.org/3/builtins/constants.html#None)]]

### whenwhere.reading.read_date(text, `*`, start=None, end=None, ref=None, order=None, after=None)

Read the date in `text`: `{date, readings, basis, ambiguous, weekday, weekday_ok}`.

`start`/`end` is the trip’s window, which settles numeric readings and missing years;
`order` forces `"DMY"` or `"MDY"`; `after` anchors a weekday-only text to the
first such weekday after that date (the day before it in the itinerary).

```pycon
>>> read_date("05/07", start="2028-05-01", end="2028-07-31")["basis"]
'both readings fall inside the trip: ask'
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

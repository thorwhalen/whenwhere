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

| [`MDY_REGIONS`](#whenwhere.reading.MDY_REGIONS)   | Regions that write numeric dates month first (CLDR short date patterns).   |
|----------------------------------------------------------------|----------------------------------------------------------------------------|
| [`COUNTED`](#whenwhere.reading.COUNTED)       | "5 nights", not the label of "Nights: 3" or "Day 2".                       |
| [`LINKING_WORDS`](#whenwhere.reading.LINKING_WORDS) | "7 de mayo", "the 7th of May", "7 d'agosto".                               |

### Functions

| [`date_order`](#whenwhere.reading.date_order)(locale)                                 | How a writer from `locale` orders a numeric date: `"DMY"`, `"MDY"`, `"YMD"`, or None when the locale does not say (no region, or a region that mixes orders).   |
|-----------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`date_tokens`](#whenwhere.reading.date_tokens)(text)                                  | The words and numbers of `text`, as matches (an ordinal ending or a dot included).                                                                              |
| [`listed_days`](#whenwhere.reading.listed_days)(text, toks, pairs, \*[, taken])        | The other days written under the month of each pair: "7, 8 et 9 mai", "May 7-9".                                                                                |
| [`numeric_readings`](#whenwhere.reading.numeric_readings)(text, \*[, order])                | The `(month, day, year or None)` readings of the first numeric date in `text`.                                                                                  |
| [`pair_days`](#whenwhere.reading.pair_days)(text, toks, \*[, taken, far])            | Which month word goes with which day number, as `{month index: day index}` in `toks`.                                                                           |
| [`read_date`](#whenwhere.reading.read_date)(text, \*[, start, end, ref, order, ...]) | Read the date in `text`: `{date, readings, basis, ambiguous, weekday, weekday_ok}`.                                                                             |
| [`weekday_dates`](#whenwhere.reading.weekday_dates)(weekday, \*, start, end)             | The dates in `start`..\`\`end\`\` (inclusive) that fall on `weekday` (0 = Monday).                                                                              |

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

`{month index: [(day index, sure), ...]}`, for the `pairs` of [`pair_days()`](#whenwhere.reading.pair_days), in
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

# whenwhere.headings

Reading day headings in itinerary drafts: “Day 3”, “Days 2-3: Hill country”,
“Tuesday, 14 March”, “Mar 9-11”, “2028-10-06”.

Parsing prose is a different job from checking intervals (`whenwhere.dates`), so it lives
here. [`day_heading()`](#whenwhere.headings.day_heading) says what a heading says (a day number, a date, a range, a label)
and never interprets it; [`shift_date()`](#whenwhere.headings.shift_date) moves a `MM-DD` by days in a counting year.

### Module Attributes

| [`DFLT_COUNTING_YEAR`](#whenwhere.headings.DFLT_COUNTING_YEAR)       | a common year (February has 28 days).                                                                                                                                |
|---------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`UNITS`](#whenwhere.headings.UNITS)                    | a unit after the second number unmakes the range.                                                                                                                    |
| [`MAX_BULLET_HEADING_WORDS`](#whenwhere.headings.MAX_BULLET_HEADING_WORDS) | A dated line in a bullet is a heading only when its text after the date is this short.                                                                               |
| [`MAX_DATED_HEADING_WORDS`](#whenwhere.headings.MAX_DATED_HEADING_WORDS)  | A dated line is a heading only when what follows the date reads as a heading, not a sentence: this short, no final full stop, not starting with a verb or a pronoun. |

### Functions

| [`day_heading`](#whenwhere.headings.day_heading)(line, \*[, bullet])    | What a day heading says, or None: `{"day", "day_end"?, "date"?, "date_end"?, "label"}`.   |
|-------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------|
| [`shift_date`](#whenwhere.headings.shift_date)(mmdd, days, \*[, year]) | A day's `MM-DD` moved by `days`, counted in `year`.                                       |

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

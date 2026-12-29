# whenwhere.mentions

Find every date mention in a text, with its span, kind and confidence.

[`find_dates()`](#whenwhere.mentions.find_dates) scans free text (a sketch, an email, a supplier’s confirmation) for what
looks like a date: ISO dates, numeric dates, a day number next to a month name in any of the
reader’s six languages, weekday names, and relative phrases (“the next day”, “the day after
the concert”, “le lendemain”). Days listed under one month (“7, 8 et 9 mai”, “May 7-9”) are
a mention each; a range gives its two ends, not the days between, which are not written.
It finds; it does not decide. Each mention is resolved with
[`whenwhere.reading.read_date()`](whenwhere.reading.html.md#whenwhere.reading.read_date) when a trip window is given, and a relative one is left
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

| [`DFLT_RISKY_WORDS`](#whenwhere.mentions.DFLT_RISKY_WORDS)   | Abbreviations that are also common words in one of the languages read.   |
|---------------------------------------------------------------------|--------------------------------------------------------------------------|
| [`DFLT_RELATIVE`](#whenwhere.mentions.DFLT_RELATIVE)      | (regex, offset in days from the anchor, or None when unknown).           |

### Functions

| [`find_dates`](#whenwhere.mentions.find_dates)(text, \*[, start, end, locale, ...])   | Every date mention in `text`, in order: `{text, span, kind, confidence, date, basis, readings, ambiguous, needs_anchor, offset_days}`.   |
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

# SPDX-License-Identifier: MIT
"""Find every date mention in a text, with its span, kind and confidence.

:func:`find_dates` scans free text (a sketch, an email, a supplier's confirmation) for what
looks like a date: ISO dates, numeric dates, a day number next to a month name in any of the
reader's six languages, weekday names, and relative phrases ("the next day", "the day after
the concert", "le lendemain"). Days listed under one month ("7, 8 et 9 mai", "May 7-9") are
a mention each; a range gives its two ends, not the days between, which are not written.
It finds; it does not decide. Each mention is resolved with
:func:`whenwhere.reading.read_date` when a trip window is given, and a relative one is left
for an anchor (``needs_anchor``).

Some month and weekday abbreviations are also ordinary words ("may", "set", "out", "ago",
"sun"); a mention built on one written in lower case gets ``confidence="low"``. What to do with
low-confidence mentions is the caller's choice, and a choice of error costs: keep them when a
missed date is the expensive error, drop them (``min_confidence="high"``) when a false date
is.

>>> [(m["text"], m["kind"], m["date"]) for m in find_dates(
...     "Arrive 7 May, ferry 8/5, the day after the concert we rest; Sunday free.",
...     start="2028-05-06", end="2028-05-12")]  # doctest: +NORMALIZE_WHITESPACE
[('7 May', 'date', '2028-05-07'), ('8/5', 'date', '2028-05-08'),
 ('the day after the concert', 'relative', None), ('Sunday', 'weekday', '2028-05-07')]
>>> [(m["text"], m["confidence"]) for m in find_dates("we may stay 3 out of 5 nights")]
[('3 out', 'low')]
>>> find_dates("we may stay 3 out of 5 nights", min_confidence="high")
[]
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from whenwhere.reading import (
    COUNTED,
    date_tokens,
    listed_days,
    pair_days,
    read_date,
)
from whenwhere.words import (
    MONTH_OR_WEEKDAY,
    month_number,
    normalize,
    weekday_number,
)

#: Abbreviations that are also common words in one of the languages read.
DFLT_RISKY_WORDS = frozenset(
    {"may", "mar", "set", "out", "ago", "sat", "sun", "wed", "mon", "sex", "dom", "gen",
     "mag", "ter", "qua", "seg", "jun", "jan", "ven", "mer", "lun", "sam", "dim", "gio",
     "jue", "vie", "mai", "dec", "fri", "thu", "tue", "nov", "oct"}
)  # fmt: skip

#: Relative date phrases: (regex, offset in days from the anchor, or None when unknown).
DFLT_RELATIVE = (
    (r"\bthe day (?:after|before) (?:the |our |his |her |their )?[\w'-]+", None),
    (r"\b(?:the )?(?:next|following) (?:day|morning|evening)\b", 1),
    (r"\bthe day after\b", 1),
    (r"\btomorrow\b", 1),
    (r"\byesterday\b", -1),
    (r"\b(?:am )?(?:nächsten|folgenden) tag\b", 1),
    (r"\blendemain\b", 1),
    (r"\bla veille\b", -1),
    (r"\bil giorno (?:dopo|seguente)\b", 1),
    (r"\bel día siguiente\b", 1),
    (r"\bno dia seguinte\b", 1),
)

_ISO = re.compile(r"\b\d{4}-\d{1,2}-\d{1,2}\b")
_NUMERIC = re.compile(
    r"(?<![\d:.,])\d{1,2}\s*[./]\s*\d{1,2}(\s*[./]\s*\d{2,4})?(?![\d:])"
)  # group 1: the year
#: Month words that are more often something else before a number: "Check-out 2 / 5".
_NOT_MONTHS = frozenset({"out", "set", "ago", "gen", "mag"})
#: The word right before a number, not in another column: the "Apr" of "Apr 2 / 5 nights".
#: Group 1: the day before that month, when it opens the line or follows a sign ("28 Apr 2 /
#: 5 night train", not "Room 12 Apr 2 / 5"); 2: the word before it, 3: the word.
_WORD_BEFORE = re.compile(
    r"(?:(?:^|[,;:.(|–-])[^\S\n]*(\d{1,2})[^\S\n]*|([^\W\d_]+)\.?[^\S\n]+)?"
    r"(?<![^\W\d_])([^\W\d_]+)\.?[^\S\n\t]?\Z",
    re.MULTILINE,
)
#: The month after a number, or after a list of days: "7. Mai", "7-9 May", "7 and 8 May".
_MONTH_AFTER = re.compile(
    r"\.?(?:[^\S\n]*(?:[-–,&]|and|et|und|y|e|to|bis|au|al|a)[^\S\n]*\d{1,2}(?:st|nd|rd|th)?\.?)*"
    r"(?:[^\S\n]+del?\b)?[^\S\n]*([^\W\d_]+)",
    re.IGNORECASE,
)
#: The year after a day and its month: "May 7, 2028", "7 de mayo de 2028", not "the 1950s".
_YEAR = re.compile(r"(?:\W*|[^\S\n]+del?[^\S\n]+)\d{4}(?!\w)\.?", re.IGNORECASE)
#: The year after the last day of a list, on its line, and not a height or a price: "May 7-9,
#: 2028", not "May 7-9, 2000 m climb".
_LIST_YEAR = re.compile(
    r"(?:,?[^\S\n]*|[^\S\n]+del?[^\S\n]+)(?:19|20)\d\d(?!\w|[-:/]\d|[^\S\n]*(?:[€$£°%]|"
    r"(?:k?m|met(?:er|re)s?|mi|miles|ft|feet|k?g|lbs?|steps|people|guests|pax|eur|euros?|usd|"
    r"gbp|chf|isk|nok|sek|dkk|kr|pts|points)\b))",
    re.IGNORECASE,
)

CONFIDENCES = ("low", "high")


def _is_day_and_count(text: str, numeric: re.Match) -> bool:
    """Whether ``numeric`` is the day of a month word and a count: "Apr 2 / 5 nights",
    "Apr 2/5 nights". Without spaces a date is more likely: "April 4/28 night flight", "mar
    2/5" (a Tuesday); and "28 Apr 2 / 5 night train" has a day before its month."""
    counted = COUNTED.match(text, numeric.end())
    if numeric[1] or not counted:
        return False
    before = _WORD_BEFORE.search(text, max(numeric.start() - 40, 0), numeric.start())
    word = normalize(before[3]) if before else ""
    if month_number(word) is None or word in _NOT_MONTHS:
        return False
    count = int(re.search(r"\d+\Z", numeric[0])[0])
    many = counted[1] is not None or count == 1  # "5 nights", not "5 night train"
    if not re.search(r"\s", numeric[0]):
        return many and word not in MONTH_OR_WEEKDAY
    if counted[2]:
        return before[1] is None
    after_weekday = before[2] and weekday_number(before[2]) is not None  # "Fri Mar 9"
    # "mar 2 / 5 día libre" is a Tuesday
    return many or after_weekday or word not in MONTH_OR_WEEKDAY


def _is_number_and_day(text: str, numeric: re.Match) -> bool:
    """Whether ``numeric`` is the end of something else and a day: "Day 3. 7 May"."""
    if numeric[1] or not re.search(r"\.\s", numeric[0]):
        return False
    after = _MONTH_AFTER.match(text, numeric.end())
    if not after or month_number(after[1]) is None:
        return False
    word = after[1]
    return not (word[0].islower() and normalize(word) in _NOT_MONTHS | {"may"})


def find_dates(
    text: str,
    *,
    start=None,
    end=None,
    locale: str | None = None,
    min_confidence: str = "low",
    risky_words: Iterable[str] = DFLT_RISKY_WORDS,
    relative: Iterable[tuple[str, int | None]] = DFLT_RELATIVE,
) -> list[dict]:
    """Every date mention in ``text``, in order: ``{text, span, kind, confidence, date,
    basis, readings, ambiguous, needs_anchor, offset_days}``.

    ``kind`` is ``date``, ``weekday`` or ``relative``. ``date`` is the ISO date when the
    mention resolves (needs ``start``/``end`` for numeric and weekday mentions), else None.
    """
    if min_confidence not in CONFIDENCES:
        raise ValueError(f"min_confidence must be one of {CONFIDENCES}")
    risky = {normalize(w) for w in risky_words}
    found: list[dict] = []
    taken: set[int] = set()  # the positions of the characters already in a mention

    def add(span, kind, confidence="high", **extra):
        if not taken.isdisjoint(range(*span)):
            return
        taken.update(range(*span))
        found.append({"text": text[span[0]:span[1]], "span": span, "kind": kind,
                      "confidence": confidence, **extra})  # fmt: skip

    def add_days(i, day, others, low):
        """The date of month word ``i``, and the other days under it, each on its own."""
        month = toks[i].group()
        last = max(i, day, *(j for j, _ in others))
        year = (_LIST_YEAR if last > max(i, day) else _YEAR).match(text, toks[last].end())
        if not year or not taken.isdisjoint(range(*year.span())):
            year = None
        for j, sure in sorted([(day, True), *others]):
            begin, stop = toks[min(i, j) if j == day else j].start(), toks[j].end()
            if j == day:
                stop = max(stop, toks[i].end())
            if year and stop == year.start():
                stop = year.end()
            written = f"{toks[j].group()} {month} {year[0] if year else ''}"
            add((begin, stop), "date", "high" if sure and not low else "low",
                written=written if others else None)  # fmt: skip

    for rx, offset in relative:
        for m in re.finditer(rx, text, re.IGNORECASE):
            add(m.span(), "relative", needs_anchor=offset is None, offset_days=offset)
    for rx in (_ISO, _NUMERIC):
        for m in rx.finditer(text):
            if rx is _ISO or not (
                _is_day_and_count(text, m) or _is_number_and_day(text, m)
            ):
                add(m.span(), "date")
    toks = date_tokens(text)
    pairs = pair_days(text, toks, taken=taken)
    listed = listed_days(text, toks, pairs, taken=taken)

    for i, t in enumerate(toks):
        word = t.group()
        w = normalize(word)
        low = w in risky and not word[0].isupper() and not word.endswith(".")
        if i in pairs:
            add_days(i, pairs[i], listed.get(i, []), low)
        elif weekday_number(w) is not None:
            add(t.span(), "weekday", "low" if low else "high")
    found.sort(key=lambda m: m["span"][0])
    out = []
    for m in found:
        if min_confidence == "high" and m["confidence"] == "low":
            continue
        m.setdefault("needs_anchor", False)
        m.setdefault("offset_days", None)
        if m["kind"] == "relative":
            m.update(date=None, basis="relative: needs the date it counts from",
                     readings=[], ambiguous=False)  # fmt: skip
        else:
            r = read_date(m.pop("written", None) or m["text"], start=start, end=end, locale=locale)
            m.update(date=r["date"] and r["date"].isoformat(), basis=r["basis"],
                     readings=r["readings"], ambiguous=r["ambiguous"])  # fmt: skip
        out.append(m)
    return out

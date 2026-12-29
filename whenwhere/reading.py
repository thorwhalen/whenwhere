# SPDX-License-Identifier: MIT
"""Reading a date written by a person, settled by the trip it belongs to.

:func:`read_date` reads ISO dates, numeric dates (``07/05``, ``7.5.``, ``7-5-28``), dates
with a month name in English, German, French, Italian, Spanish or Portuguese ("7 May",
"May 7th", "7. Mai", "le 7 mai", "7 de mayo"), with or without a weekday and a year, and
weekday-only headings ("Tuesday") anchored to the trip. It never guesses silently: it returns
every reading, the one it chose (or ``None``), and the basis of the choice:

- a numeric date is read both ways (day first and month first); the reading inside the trip
  wins; if both fit, nothing is chosen and the caller asks;
- a missing year comes from the trip's window, which handles a trip across the December to
  January turn; with no window, from the reference date (:func:`whenwhere.resolve_year`);
- a weekday that disagrees with the date is reported, not corrected;
- "mar" is March or Tuesday (mardi, martedì, martes), as the words around it say.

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
"""

from __future__ import annotations

import datetime as dt
import re
from collections.abc import Container, Mapping

from whenwhere.dates import as_date, resolve_year
from whenwhere.headings import UNITS
from whenwhere.words import (
    MONTH_OR_WEEKDAY,
    month_number,
    normalize,
    weekday_number,
)

ORDERS = ("DMY", "MDY")

#: Regions that write numeric dates month first (CLDR short date patterns). Everything else
#: is day first, except :data:`YMD_REGIONS`; a region in :data:`MIXED_REGIONS` gives no order.
MDY_REGIONS = frozenset(
    {"US", "PH", "FM", "MH", "PW", "AS", "GU", "MP", "PR", "UM", "VI"}
)
YMD_REGIONS = frozenset({"CN", "JP", "KR", "TW", "HU", "LT", "MN", "IR", "KP"})
MIXED_REGIONS = frozenset({"CA"})


def date_order(locale: str | None) -> str | None:
    """How a writer from ``locale`` orders a numeric date: ``"DMY"``, ``"MDY"``, ``"YMD"``,
    or None when the locale does not say (no region, or a region that mixes orders).

    >>> date_order("en-US"), date_order("fr_FR"), date_order("en-GB"), date_order("ja-JP")
    ('MDY', 'DMY', 'DMY', 'YMD')
    >>> date_order("en"), date_order("en-CA"), date_order(None)
    (None, None, None)
    """
    if not locale:
        return None
    parts = locale.replace("_", "-").split("-")
    region = next((x.upper() for x in parts[1:] if len(x) == 2 and x.isalpha()), None)
    if region is None or region in MIXED_REGIONS:
        return None
    if region in MDY_REGIONS:
        return "MDY"
    return "YMD" if region in YMD_REGIONS else "DMY"


_ISO = re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b")
_NUMERIC = re.compile(
    r"(?<![\d:])(\d{1,2})\s*[./-]\s*(\d{1,2})(?:\s*[./-]\s*(\d{2,4}))?(?![\d:])"
)
_TOKEN = re.compile(
    r"[^\W\d_]+(?:-feira)?\.?|\d+(?:st|nd|rd|th|er|º|ª|°)?\.?", re.IGNORECASE
)
#: A time of day: "10:30", "9h", "9h30".
_CLOCK = re.compile(r"\d{1,2}(?::\d{2}|h(?:\d{2})?\b)", re.IGNORECASE)
#: What follows a number that is a time, a distance or a count of nights: "9 am", "12 km",
#: or a price ("25 €", but the sign of "Apr 2 $450" belongs to the 450).
_MEASURED = re.compile(rf"\s*(?:{UNITS}\b|[€$£](?!\s*\d))", re.IGNORECASE)
#: Nights, days or people on the line of the number that counts them: "5 nights", not the
#: label of "Nights: 3" or "Day 2". Group 1: more than one; 2: one, or an English adjective
#: ("a 5 night stay"); 3: one, in the other languages.
COUNTED = re.compile(
    r"[^\S\n]*(?:(nights|nuits|noches|notti|noites|nächte"
    r"|days|jours|días|dias|giorni|tage"
    r"|people|persons|guests|adults|pax|pers|personnes|personas|persone|pessoas|personen)"
    r"|(night|day|person|guest|adult)"
    r"|(nuit|noche|notte|noite|nacht|jour|día|dia|giorno|tag|personne|persona|pessoa))"
    r"\b(?!\s*:|\s*\d)",
    re.IGNORECASE,
)
#: A price before another count: the "€" of "25 € 2 pers" goes with the 25.
_PRICED = re.compile(r"\s*[€$£]\s*(\d+)")
#: What may stand between a day and its month when the two are written as one date.
_JOINED = re.compile(r"[^\S\n]*|[-–/'’]")
#: What may stand between two days of a range or a list.
_LISTED = re.compile(r"[^\S\n]*[-–/,]?[^\S\n]*")
#: An English ordinal: "9th".
_ORDINAL = re.compile(r"(?:st|nd|rd|th)\b", re.IGNORECASE)
#: The ending of any ordinal: "7th", "1er", "1º".
_ORDINAL_END = re.compile(r"[^\W\d]|[º°]")
#: Words that link a day and a month: "7 de mayo", "the 7th of May", "7 d'agosto".
LINKING_WORDS = frozenset({"de", "del", "di", "d", "of", "the"})
#: Month abbreviations that are also English words: "Mar 9 may work", "12 set lunches".
_ENGLISH_WORDS = frozenset({"may", "set", "out", "ago", "gen", "mag"})
#: Words of a range or a list of days: "mar 9 al jue 11 de mayo", "mar. 9 et mer. 10 mai".
_RANGE_WORDS = LINKING_WORDS - {"of", "the"} | {"al", "au", "a", "et", "y", "e", "le"}
#: Words and signs that join two days under one month: "7 et 9 mai", "May 7 - 9".
_LIST_WORDS = frozenset(
    {"and", "or", "to", "till", "until", "through", "und", "oder", "bis", "et", "ou", "au",
     "e", "o", "al", "y", "a", "ate"}
)  # fmt: skip
_LIST_SIGNS = frozenset({"-", "–", "—", "&", "+"})
#: Articles that may stand before a day of a list: "le 7 et le 9 mai".
_ARTICLES = frozenset({"the", "le", "el", "il", "der", "den", "dem", "o"})
#: What a number right after it names, so that it starts no list: "Room 12 - 14 May".
_NUMBERED = frozenset(
    {"room", "gate", "table", "terminal", "platform", "bus", "flight", "zimmer", "tisch",
     "gleis", "chambre", "porte", "camera", "habitacion", "mesa", "quarto"}
)  # fmt: skip
#: Before or after the digits of a number that is part of a longer one: "7.50", "1,200".
_LONGER_BEFORE = re.compile(r"(?:\d[.:/,]|[^\W\d]|[€$£#])\Z")
_LONGER_AFTER = re.compile(r"[.:/]\d|,\d{3}|\s*%")


def _window(start, end):
    if start is None and end is None:
        return None
    s = as_date(start) if start is not None else None
    e = as_date(end) if end is not None else s
    return s or e, e


def _year_for(month: int, day: int, window, ref) -> tuple[dt.date | None, str]:
    """The year of ``month``/``day``: inside the window if possible, else nearest it."""
    if window:
        s, e = window
        cands = []
        for year in range(s.year - 1, e.year + 2):
            try:
                cands.append(dt.date(year, month, day))
            except ValueError:
                continue
        if not cands:
            return None, "no such day"
        inside = [c for c in cands if s <= c <= e]
        if inside:
            return inside[0], "year from the trip"
        best = min(cands, key=lambda c: min(abs((c - s).days), abs((c - e).days)))
        return best, "year nearest the trip (outside it)"
    try:
        return resolve_year(month, day, ref=ref or dt.date.today())[
            0
        ], "year from the reference date"
    except ValueError:
        return None, "no such day"


def _date_or_none(year, month, day) -> dt.date | None:
    try:
        return dt.date(year, month, day)
    except ValueError:
        return None


def _full_year(y: str) -> int:
    n = int(y)
    return n + 2000 if len(y) <= 2 else n


def numeric_readings(
    text: str, *, order: str | None = None
) -> list[tuple[int, int, int | None]]:
    """The ``(month, day, year or None)`` readings of the first numeric date in ``text``.

    ``order`` is ``"DMY"``, ``"MDY"`` or ``None`` (both).

    >>> numeric_readings("07/05"), numeric_readings("25.12.28"), numeric_readings("7/7")
    ([(5, 7, None), (7, 5, None)], [(12, 25, 2028)], [(7, 7, None)])
    """
    m = _NUMERIC.search(text)
    if not m:
        return []
    a, b = int(m[1]), int(m[2])
    year = _full_year(m[3]) if m[3] else None
    orders = ORDERS if order is None else (order.upper(),)
    out = []
    for o in orders:
        month, day = (b, a) if o == "DMY" else (a, b)
        if 1 <= month <= 12 and 1 <= day <= 31 and (month, day, year) not in out:
            if year is None or _date_or_none(year, month, day):
                out.append((month, day, year))
    return out


def weekday_dates(weekday: int, *, start, end) -> list[dt.date]:
    """The dates in ``start``..``end`` (inclusive) that fall on ``weekday`` (0 = Monday).

    >>> weekday_dates(1, start="2028-05-01", end="2028-05-14")
    [datetime.date(2028, 5, 2), datetime.date(2028, 5, 9)]
    """
    s, e = as_date(start), as_date(end)
    first = s + dt.timedelta(days=(weekday - s.weekday()) % 7)
    return (
        [first + dt.timedelta(days=7 * k) for k in range((e - first).days // 7 + 1)]
        if first <= e
        else []
    )


def date_tokens(text: str) -> list[re.Match]:
    """The words and numbers of ``text``, as matches (an ordinal ending or a dot included).

    >>> [t.group() for t in date_tokens("Sept. 7th, 10:30")]
    ['Sept.', '7th', '10', '30']
    """
    return list(_TOKEN.finditer(text))


def pair_days(
    text: str, toks: list[re.Match], *, taken: Container[int] = (), far: bool = False
) -> dict[int, int]:
    """Which month word goes with which day number, as ``{month index: day index}`` in ``toks``.

    Each number serves one month. Days written as one date with their month ("7 May", "May
    7", "7 de mayo") are paired first; then those with something in between ("May, 7") or
    that seem to count something else ("10:30 May"); then, with ``far``, those with any one
    word in between. A token that starts at a position in ``taken`` is left out.

    >>> def pairs(text):
    ...     toks = date_tokens(text)
    ...     return [(toks[i].group(), toks[j].group()) for i, j in pair_days(text, toks).items()]
    >>> pairs("May 30 - June 2"), pairs("at 10:30 May 8"), pairs("mar. 7 mai")
    ([('May', '30'), ('June', '2')], [('May', '8')], [('mai', '7')])
    """
    clocks = {p for m in _CLOCK.finditer(text) for p in range(*m.span())}
    free = [i for i, t in enumerate(toks) if t.start() not in taken]
    days = {
        i: _counts_else(text, toks, i, clocks)
        for i in free
        if _is_number(toks[i]) and 1 <= _number(toks[i]) <= 31
    }

    def day_is_taken(i):  # in "7/8 May 9 am" the 9 is not the day of May
        before = toks[i - 1]
        taken_day = before.start() in taken and _is_number(before)
        return (
            i > 0
            and taken_day
            and 1 <= _number(before) <= 31  # not the "45" of "10.45 May 7"
            and _joined(text, before, toks[i])
        )

    months = [i for i in free if month_number(toks[i].group()) and not day_is_taken(i)]
    tuesdays: set[int] = set()
    # from the end: in "mar. 9 - mar. 16 avril" the second one settles the first
    for i in reversed(months):
        if _is_weekday(text, toks, i, days, clocks, tuesdays):
            tuesdays.add(i)

    def in_a_clock(j):  # the 30 of "10:30 May 2 people" is no better a day than the 2
        return j in days and toks[j].start() in clocks

    pairs: dict[int, int] = {}
    for allowed in range(3 if far else 2):
        for i in months:
            if i in pairs or i in tuesdays:
                continue
            # "Room 12 May 7 - May 9": both months have the day after them
            near = (i + 1,) if _starts_month_first(text, toks, i, days) else ()
            beside = sorted((i - 1, i - 2, i + 1, i + 2), key=in_a_clock)
            for j in (*near, *beside):
                if j in days and _looseness(text, toks, i, j, days) == allowed:
                    pairs[i] = j
                    del days[j]
                    break
    return dict(sorted(pairs.items()))


def listed_days(
    text: str, toks: list[re.Match], pairs: Mapping[int, int], *, taken: Container[int] = ()
) -> dict[int, list[tuple[int, bool]]]:
    """The other days written under the month of each pair: "7, 8 et 9 mai", "May 7-9".

    ``{month index: [(day index, sure), ...]}``, for the ``pairs`` of :func:`pair_days`, in
    the order of the text. The days go up, and lie on the side of the month where its own
    day is. A range gives its two ends, as they are what is written. Not ``sure``: a day
    after a bare comma that is not the next one, or one with a word after it ("May 7 and 8
    friends").

    >>> def listed(text):
    ...     toks = date_tokens(text)
    ...     found = listed_days(text, toks, pair_days(text, toks))
    ...     return [toks[j].group() for days in found.values() for j, _ in days]
    >>> listed("7, 8 et 9 mai"), listed("May 7-9"), listed("Room 12, 7 May")
    (['7', '8'], ['9'], [])
    """
    clocks = {p for m in _CLOCK.finditer(text) for p in range(*m.span())}
    used = set(pairs.values())

    def is_day(j):
        t = toks[j]
        digits = t.start() + len(re.match(r"\d+", t.group())[0])
        return (
            j not in used
            and t.start() not in taken
            and 1 <= _number(t) <= 31
            and not _counts_else(text, toks, j, clocks)
            and not COUNTED.match(text, t.end())
            and not _LONGER_BEFORE.search(text, max(t.start() - 2, 0), t.start())
            and not _LONGER_AFTER.match(text, digits)
        )

    out: dict[int, list[tuple[int, bool]]] = {}
    for i, first in pairs.items():
        step = 1 if first > i else -1
        chain: list[tuple[int, str]] = []  # each further day, and how it is linked
        at = first
        while (found := _next_number(toks, at, step)) is not None and is_day(found):
            if (_number(toks[found]) - _number(toks[at])) * step <= 0:
                break
            link = _link(text, toks, min(at, found), max(at, found))
            if link is None:
                break
            chain.append((found, link))
            at = found
        days = _trusted(text, toks, first, chain, step)
        if days:
            out[i] = sorted(days)
    return out


def _next_number(toks, at: int, step: int) -> int | None:
    """The next number after (or before) token ``at``, past at most three words."""
    for k in range(at + step, at + 5 * step, step):
        if not 0 <= k < len(toks):
            return None
        if _is_number(toks[k]):
            return k
    return None


def _link(text: str, toks, a: int, b: int) -> str | None:
    """How the numbers ``a`` and ``b`` are listed: ``"word"`` ("7 and 8", "7-8"), ``"comma"``,
    or None when they are not."""
    words = [normalize(t.group()) for t in toks[a + 1 : b]]
    joining = [w for w in words if w in _LIST_WORDS]
    for t, w in zip(toks[a + 1 : b], words):
        if w not in _LIST_WORDS | _ARTICLES and weekday_number(t.group()) is None:
            return None
    ends = [t.end() for t in toks[a:b]]
    signs = "".join(text[e : t.start()] for e, t in zip(ends, toks[a + 1 : b + 1]))
    if "\n" in signs or "\t" in signs:
        return None
    signs = signs.replace(" ", "").replace("\xa0", "")
    if len(joining) > 1 or signs not in _LIST_SIGNS | {"", ","}:
        return None
    if joining or signs in _LIST_SIGNS:
        return "word" if not (joining and signs in _LIST_SIGNS) else None
    return "comma" if signs else None


def _trusted(text: str, toks, first: int, chain, step: int) -> list[tuple[int, bool]]:
    """The days of ``chain`` that are a list with day ``first``, each with whether it is sure."""

    def follows(j, before):  # the next day of the calendar
        return abs(_number(toks[j]) - _number(toks[before])) == 1

    def is_numbered(j):  # "Room 12 - 14 May"
        return (
            j > 0
            and normalize(toks[j - 1].group()) in _NUMBERED
            and _joined(text, toks[j - 1], toks[j])
        )

    befores = [first, *(j for j, _ in chain)]
    if step < 0 and chain and is_numbered(chain[-1][0]):
        chain = chain[:-1]
    if not any(link == "word" for _, link in chain):  # "Room 6, 7 May"
        if len(chain) < 2 or not all(follows(j, b) for (j, _), b in zip(chain, befores)):
            return []
    out, sure = [], True
    for (j, link), before in zip(chain, befores):
        sure = sure and (link == "word" or follows(j, before))
        out.append((j, sure and not (step > 0 and _has_word_after(text, toks, j))))
    return out


def _has_word_after(text: str, toks, j: int) -> bool:
    """A lower-case word follows number ``j``: it may count that ("8 friends")."""
    if j + 1 >= len(toks) or not _joined(text, toks[j], toks[j + 1]):
        return False
    word = toks[j + 1].group()
    return word[0].islower() and normalize(word) not in _LIST_WORDS


def _starts_month_first(text: str, toks, i: int, days: Mapping[int, bool]) -> bool:
    """Whether month ``i`` opens a range with the month first on both sides: "May 7 - May 9"."""
    return (
        i + 3 < len(toks)
        and _own_day(text, toks, i, days)
        and month_number(toks[i + 2].group()) is not None
        and _own_day(text, toks, i + 2, days)
        and text[toks[i + 1].end() : toks[i + 2].start()].strip() in _LIST_SIGNS
    )


def _joined(text: str, a: re.Match, b: re.Match) -> bool:
    """Neighbours ``a`` and ``b`` are written as one, with no punctuation or line end."""
    return bool(_JOINED.fullmatch(text, a.end(), b.start()))


def _counts_else(text: str, toks, j: int, clocks: Container[int]) -> bool:
    """Number ``j`` seems to count something else than the days of a month: "10:30", "9 am",
    "Gate B3", or the 3 of a heading "Day 3 May 7"."""
    t = toks[j]
    if t.start() in clocks or _MEASURED.match(text, t.end()):
        return True
    if not _ORDINAL_END.search(t.group()) and _is_count(text, t.end(), _number(t)):
        return True
    if (price := _PRICED.match(text, t.end())) and _is_count(text, price.end(), 2):
        return True  # "25 € 2 pers"
    if j == 0:
        return False
    before = toks[j - 1]
    if before.end() == t.start() and before.group()[-1].isalpha():
        return month_number(before.group()) is None  # not "May7"
    if normalize(before.group()) != "day":
        return False
    return (  # a heading's "Day 3", not "Rest day 7 May"
        j == 1
        or toks[j - 2].group()[-1] == "."
        or not _joined(text, toks[j - 2], before)
    )


def _is_count(text: str, end: int, number: int) -> bool:
    """Whether the ``number`` that ends at ``end`` counts nights, days or people: "2 nuits",
    "1 night", not the 7 of "May 7 day trip"."""
    counted = COUNTED.match(text, end)
    return bool(counted and (counted[1] or number == 1))


def _own_day(text: str, toks, i: int, days: Mapping[int, bool]) -> bool:
    """Whether a day of its own follows the month word ``i``: "apr 2" in "mar 28 - apr 2"."""
    return days.get(i + 1) is False and _joined(text, toks[i], toks[i + 1])


def _looseness(text: str, toks, i: int, j: int, days: Mapping[int, bool]) -> int:
    """0 when month ``i`` and day ``j`` are written as one date; 2 when a word stands between
    them; else 1: there is punctuation, the number seems to count something else, or it comes
    after a month whose name is not English ("ago 7 May"), as only English writes "May 7"."""
    span = toks[min(i, j) : max(i, j) + 1]
    if len(span) == 3 and normalize(span[1].group()) not in LINKING_WORDS:
        return 2
    joined = all(_joined(text, a, b) for a, b in zip(span, span[1:]))
    if len(span) == 3 and not joined:
        return 2
    after = (
        j > i
        and not month_number(toks[i].group(), languages=("en",))
        and not (  # in "Abr 28-May 2" each month has the day after it
            j + 1 < len(toks)
            and month_number(toks[j + 1].group())
            and _own_day(text, toks, j + 1, days)
        )
    )
    return 0 if joined and not days[j] and not after else 1


def _is_weekday(text, toks, i: int, days: Mapping[int, bool], clocks, tuesdays) -> bool:
    """Whether the month word ``i`` is a weekday here: "mar. 7 mai", "mar. 9 - jeu. 11 mai",
    "mar 9h30". ``tuesdays`` are the later ones already known to be."""
    j = i + 1
    word = toks[i].group()
    if normalize(word) not in MONTH_OR_WEEKDAY:
        return False
    if (  # "ago 13-mar ago 15": the 13 has its month, and so has the 15
        1 < i < len(toks) - 2
        and month_number(toks[i - 2].group()) is not None
        and _own_day(text, toks, i - 2, days)
        and month_number(toks[j].group()) is not None
        and _joined(text, toks[i], toks[j])
        and _own_day(text, toks, j, days)
    ):
        return True
    if j not in days:
        return False
    if any(
        k in days and not _looseness(text, toks, i, k, days) for k in (i - 1, i - 2)
    ):
        return False  # "9 mar.", "9 de mar"
    if i and weekday_number(toks[i - 1].group()) is not None:
        if _joined(text, toks[i - 1], toks[i]):
            return False  # "Thu Mar 9"
    if toks[j].start() in clocks:
        return word[0].islower()  # "mar 9h30", not "Mar 9:10 km walk"
    month = None
    for k in range(j + 1, len(toks)):
        if not _LISTED.fullmatch(text, toks[k - 1].end(), toks[k].start()):
            return False
        w = toks[k].group()
        if month_number(w) is not None and k not in tuesdays:
            month = k
            break
        listed = k in days or weekday_number(w) is not None
        if not listed and normalize(w) not in _RANGE_WORDS:
            return False
    if month is None:
        return False
    day = (
        month - 2 if normalize(toks[month - 1].group()) in LINKING_WORDS else month - 1
    )
    if day not in days or (day == j and _own_day(text, toks, month, days)):
        return False  # "mar 28 - apr 2"
    # a month name that is not English, with no day after it, has the day before it
    named = [t.group() for t in toks[j + 1 : month + 1] if _is_date_word(t.group())]
    also_english = named[-1] in _ENGLISH_WORDS
    if not all(
        _is_date_word(w, languages=("en",))
        for w in named[: -1 if also_english else None]
    ):
        return True
    if day != j or _ORDINAL.search(toks[j].group()):
        return False
    if also_english:  # "mar 9 may", not "Mar 9 may work" or "mar 9, may work"
        span = toks[j : month + 1]
        joined = all(_joined(text, a, b) for a, b in zip(span, span[1:]))
        return word[0].islower() and joined
    return True


def _is_number(token: re.Match) -> bool:
    return token.group()[0].isdecimal()  # what \d matches: not the "²" of "30 m ²"


def _number(token: re.Match) -> int:
    """The number written, or 0 when it is too long to be a day or a year."""
    digits = re.match(r"\d+", token.group())[0]
    return int(digits) if len(digits) <= 4 else 0


def _is_date_word(word: str, **languages) -> bool:
    return (
        month_number(word, **languages) is not None
        or weekday_number(word, **languages) is not None
    )


def _textual(text: str):
    """``(month, day, year, weekday, unclear)`` read from words, any of the six languages;
    ``unclear`` for a text that starts with "mar 9", which may be a Tuesday ("Mar 9" and
    "9 mar" are in March)."""
    toks = date_tokens(text)
    pairs = pair_days(text, toks, far=True)
    weekdays = (weekday_number(t.group()) for i, t in enumerate(toks) if i not in pairs)
    weekday = next((n for n in weekdays if n is not None), None)
    if not pairs:
        return None, None, None, weekday, False
    i, j = next(iter(pairs.items()))
    years = [
        _number(t)
        for t in toks[max(i - 4, 0) : i + 5]
        if _is_number(t) and _number(t) >= 1900
    ]
    year = years[0] if years else None
    word = toks[i].group()
    unclear = (
        normalize(word) in MONTH_OR_WEEKDAY
        and word[0].islower()
        and (i, j) == (0, 1)  # not "deposit paid mar 9"
        and weekday is None
    )
    return month_number(word), _number(toks[j]), year, weekday, unclear


def _by_locale(pool, text, *, order, locale):
    """The reading in ``pool`` that the writer's locale gives, or None."""
    lo = date_order(locale) if order is None else None
    if lo not in ORDERS:
        return None
    for mo, da, yr in numeric_readings(text, order=lo):
        for d in pool:
            if (d.month, d.day) == (mo, da) and (yr is None or d.year == yr):
                return d
    return None


def read_date(
    text: str,
    *,
    start=None,
    end=None,
    ref=None,
    order: str | None = None,
    locale: str | None = None,
    after=None,
) -> dict:
    """Read the date in ``text``: ``{date, readings, basis, ambiguous, weekday, weekday_ok}``.

    ``start``/``end`` is the trip's window, which settles numeric readings and missing years;
    ``order`` forces ``"DMY"`` or ``"MDY"``; ``locale`` (the writer's: ``"en-US"``,
    ``"fr-FR"``) only breaks a tie the trip cannot settle, and the basis says so; ``after`` anchors a weekday-only text to the
    first such weekday after that date (the day before it in the itinerary).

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
    """
    window = _window(start, end)
    out = {"date": None, "readings": [], "basis": "no date found", "ambiguous": False,
           "weekday": None, "weekday_ok": None}  # fmt: skip

    def done(date, basis, readings):
        out.update(date=date, basis=basis, readings=[d.isoformat() for d in readings])
        if out["weekday"] is not None and date is not None:
            out["weekday_ok"] = date.weekday() == out["weekday"]
        return out

    month, day, year, weekday, unclear = _textual(text)
    out["weekday"] = weekday
    if m := _ISO.search(text):
        d = _date_or_none(int(m[1]), int(m[2]), int(m[3]))
        return done(d, "ISO date" if d else "no such day", [d] if d else [])
    if month and day:
        if year:
            d = _date_or_none(year, month, day)
            return done(d, "written in full" if d else "no such day", [d] if d else [])
        d, basis = _year_for(month, day, window, ref)
        if unclear and window and not (d and window[0] <= d <= window[1]):
            tuesdays = [
                t
                for t in weekday_dates(1, start=window[0], end=window[1])
                if t.day == day
            ]
            if len(tuesdays) == 1:
                out["weekday"] = 1
                basis = "a Tuesday, the only reading inside the trip"
                return done(tuesdays[0], basis, [*([d] if d else []), *tuesdays])
        return done(d, basis, [d] if d else [])
    readings = []
    for mo, da, yr in numeric_readings(text, order=order):
        if yr:
            d = _date_or_none(yr, mo, da)
        else:
            d = _year_for(mo, da, window, ref)[0]
        if d and d not in readings:
            readings.append(d)
    if readings:
        if len(readings) == 1:
            return done(readings[0], "the only reading", readings)
        if window:
            inside = [d for d in readings if window[0] <= d <= window[1]]
            if len(inside) == 1:
                return done(inside[0], "the only reading inside the trip", readings)
            if inside:
                pool, why = inside, "both readings fall inside the trip"
            else:
                pool, why = readings, "no reading inside the trip"
        else:
            pool, why = readings, "day first or month first"
        pref = _by_locale(pool, text, order=order, locale=locale)
        if pref is not None:
            word = "day first" if date_order(locale) == "DMY" else "month first"
            return done(
                pref, f"{why}: {word}, the writer's locale ({locale})", readings
            )
        out["ambiguous"] = True
        return done(None, f"{why}: ask" if window else f"{why}? ask", readings)
    if weekday is not None and window:
        cands = weekday_dates(weekday, start=window[0], end=window[1])
        if after is not None:
            a = as_date(after)
            later = [c for c in cands if c > a]
            if later:
                name = dt.date(2001, 1, 1 + weekday).strftime("%A")
                return done(later[0], f"the first {name} after {a}", cands)
        if len(cands) == 1:
            return done(cands[0], "the only such weekday in the trip", cands)
        out["ambiguous"] = bool(cands)
        return done(
            None,
            "several such weekdays in the trip: anchor it"
            if cands
            else "no such weekday in the trip",
            cands,
        )
    return out

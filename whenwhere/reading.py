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
- a weekday that disagrees with the date is reported, not corrected.

>>> r = read_date("07/05", start="2028-05-03", end="2028-05-12")
>>> r["date"], r["readings"], r["basis"]
(datetime.date(2028, 5, 7), ['2028-05-07', '2028-07-05'], 'the only reading inside the trip')
>>> read_date("Jan 2", start="2028-12-28", end="2029-01-04")["date"]
datetime.date(2029, 1, 2)
>>> r = read_date("Mittwoch, 3. Mai", start="2028-05-01", end="2028-05-09")
>>> r["date"], r["weekday_ok"]
(datetime.date(2028, 5, 3), True)
"""

from __future__ import annotations

import datetime as dt
import re

from whenwhere.dates import as_date, resolve_year
from whenwhere.words import month_number, normalize, weekday_number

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
    r"[^\W\d_]+(?:-feira)?\.?|\d+(?:st|nd|rd|th|er|º|ª|\.)?", re.UNICODE
)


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


def _textual(text: str):
    """``(month, day, year, weekday)`` read from words, any of the six languages."""
    toks = [t for t in _TOKEN.findall(text)]
    words = [(i, normalize(t)) for i, t in enumerate(toks) if not t[0].isdigit()]
    nums = {
        i: int(re.match(r"\d+", t)[0]) for i, t in enumerate(toks) if t[0].isdigit()
    }
    weekday = next(
        (
            weekday_number(w)
            for _, w in words
            if len(w) >= 3 and weekday_number(w) is not None
        ),
        None,
    )
    month = day = year = None
    for i, w in words:
        n = month_number(w) if len(w) >= 3 else None
        if n is None:
            continue
        near = [
            j for j in (i - 1, i + 1, i - 2, i + 2) if j in nums and 1 <= nums[j] <= 31
        ]
        if near:
            month, day = n, nums[near[0]]
            years = [v for j, v in nums.items() if v >= 1900 and abs(j - i) <= 4]
            year = years[0] if years else None
            break
    return month, day, year, weekday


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

    month, day, year, weekday = _textual(text)
    out["weekday"] = weekday
    if m := _ISO.search(text):
        d = _date_or_none(int(m[1]), int(m[2]), int(m[3]))
        return done(d, "ISO date" if d else "no such day", [d] if d else [])
    if month and day:
        if year:
            d = _date_or_none(year, month, day)
            return done(d, "written in full" if d else "no such day", [d] if d else [])
        d, basis = _year_for(month, day, window, ref)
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

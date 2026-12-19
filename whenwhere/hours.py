# SPDX-License-Identifier: MIT
"""Times of day: plausible hours for a kind of activity, and opening hours.

Two different questions, kept apart:

- :func:`plausible_time`: is 02:00 a plausible time to *visit a museum* at all? Answered from
  a table of windows per activity category (:data:`DFLT_WINDOWS`), which a caller replaces or
  extends: the table is a default, not the truth about any one place.
- :func:`open_at` / :func:`open_during`: is *this* place open then? Answered from its opening
  hours in the OpenStreetMap ``opening_hours`` syntax ("Mo-Fr 09:00-17:00; Sa 10:00-14:00").
  The built-in parser (:func:`parse_opening_hours`) reads a common subset and says
  ``unknown`` on anything else; pass ``parser=`` to use a full implementation.

Times are minutes since midnight internally; a window that crosses midnight ("22:00-02:00")
ends after 1440.
"""

from __future__ import annotations

import datetime as dt
import re
from collections.abc import Callable, Mapping

from whenwhere.base import ERROR, MET, UNKNOWN, VIOLATED, WARNING, Finding

MINUTES_PER_DAY = 24 * 60

#: Plausible local-time windows per activity category, as ``"HH:MM-HH:MM"``. Generic defaults:
#: a client or a dataset with real hours should override them.
DFLT_WINDOWS: dict[str, str] = {
    "museum": "09:00-19:00",
    "sight": "07:00-21:00",
    "tour": "07:00-21:00",
    "activity": "07:00-22:00",
    "shop": "08:00-21:00",
    "breakfast": "06:00-11:00",
    "lunch": "11:00-15:30",
    "dinner": "17:00-23:30",
    "meal": "06:00-23:59",
    "bar": "16:00-03:00",
    "show": "10:00-23:59",
    "check-in": "12:00-23:59",
    "check-out": "05:00-12:00",
    "transfer": "00:00-24:00",
    "flight": "00:00-24:00",
    "train": "04:00-01:00",
}

_WEEKDAYS = ("mo", "tu", "we", "th", "fr", "sa", "su")


def as_minutes(t) -> int:
    """Minutes since midnight from ``"HH:MM"``, a ``time`` or a ``datetime``.

    >>> as_minutes("09:30"), as_minutes(dt.time(23, 59)), as_minutes("24:00")
    (570, 1439, 1440)
    """
    if isinstance(t, dt.datetime):
        t = t.time()
    if isinstance(t, dt.time):
        return t.hour * 60 + t.minute
    if isinstance(t, str):
        m = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*", t)
        if not m or int(m[1]) > 24 or int(m[2]) > 59 or (int(m[1]) == 24 and int(m[2])):
            raise ValueError(f"not a time of day: {t!r}")
        return int(m[1]) * 60 + int(m[2])
    raise TypeError(f"not a time: {t!r}")


def parse_window(window: str) -> tuple[int, int]:
    """``"HH:MM-HH:MM"`` as minutes; an end at or before the start crosses midnight.

    >>> parse_window("09:00-17:00"), parse_window("22:00-02:00")
    ((540, 1020), (1320, 1560))
    """
    start, end = (as_minutes(x) for x in window.split("-"))
    if end <= start:
        end += MINUTES_PER_DAY
    return start, end


def _in_window(minute: int, window: tuple[int, int]) -> int | None:
    """Minutes inside ``window`` (distance to its nearer edge), or None when outside."""
    start, end = window
    for m in (minute, minute + MINUTES_PER_DAY):
        if start <= m <= end:
            return min(m - start, end - m)
    return None


def _distance_outside(minute: int, window: tuple[int, int]) -> int:
    start, end = window
    cands = [
        abs(m - edge)
        for m in (minute, minute + MINUTES_PER_DAY, minute - MINUTES_PER_DAY)
        for edge in (start, end)
    ]
    return min(cands)


def plausible_time(
    t,
    category: str,
    *,
    windows: Mapping[str, str] = DFLT_WINDOWS,
    subject: str = "",
    severity: str = WARNING,
) -> Finding:
    """Is local time ``t`` plausible for an activity of ``category``?

    >>> plausible_time("10:30", "museum").outcome
    'met'
    >>> f = plausible_time("02:00", "museum")
    >>> f.outcome, f.margin
    ('violated', -420)
    >>> plausible_time("01:00", "bar").outcome, plausible_time("10:00", "zorbing").outcome
    ('met', 'unknown')
    """
    ev = {"time": str(t), "category": category}
    if category not in windows:
        return Finding("plausible-time", subject, UNKNOWN, severity,
                       f"no time window known for {category!r}", evidence=ev)  # fmt: skip
    window = parse_window(windows[category])
    ev["window"] = windows[category]
    minute = as_minutes(t)
    inside = _in_window(minute, window)
    if inside is not None:
        return Finding(
            "plausible-time", subject, MET, severity, "", inside, "minutes", ev
        )
    gap = _distance_outside(minute, window)
    return Finding("plausible-time", subject, VIOLATED, severity,
                   f"{t} is outside the usual {windows[category]} for a {category}",
                   -gap, "minutes", ev)  # fmt: skip


# --------------------------------------------------------------------------- opening hours

WeekHours = dict[
    int, list[tuple[int, int]]
]  # weekday (0 = Monday) -> windows in minutes


def _days(spec: str) -> list[int]:
    out: list[int] = []
    for part in spec.split(","):
        part = part.strip().lower()
        if "-" in part:
            a, b = (_WEEKDAYS.index(x[:2]) for x in part.split("-"))
            out += [d % 7 for d in range(a, b + 1 if b >= a else b + 8)]
        else:
            out.append(_WEEKDAYS.index(part[:2]))
    return out


_RULE = re.compile(
    r"^(?P<days>(?:mo|tu|we|th|fr|sa|su)(?:\s*[-,]\s*(?:mo|tu|we|th|fr|sa|su))*)?\s*"
    r"(?P<times>off|closed|\d{1,2}:\d{2}\s*-\s*\d{1,2}:\d{2}"
    r"(?:\s*,\s*\d{1,2}:\d{2}\s*-\s*\d{1,2}:\d{2})*)?$",
    re.IGNORECASE,
)


def parse_opening_hours(spec: str) -> WeekHours:
    """A common subset of OpenStreetMap ``opening_hours``, as windows per weekday.

    Reads ``24/7``, rules separated by ``;``, weekday lists and ranges (``Mo-Fr``,
    ``Mo,We``, ``Fr-Mo``), one or more time ranges, and ``off`` / ``closed``. A later rule
    replaces earlier ones for the days it names, as in OSM. Anything else (public-holiday
    rules, months, week numbers, sunrise) raises ``ValueError``: the checks turn that into an
    ``unknown`` finding rather than a guess.

    >>> h = parse_opening_hours("Mo-Fr 09:00-17:00; Sa 10:00-14:00; Su off")
    >>> h[0], h[5], h[6]
    ([(540, 1020)], [(600, 840)], [])
    >>> parse_opening_hours("24/7")[3]
    [(0, 1440)]
    >>> parse_opening_hours("Tu-Su 10:00-18:00")[0]
    []
    """
    spec = spec.strip()
    if spec == "24/7":
        return {d: [(0, MINUTES_PER_DAY)] for d in range(7)}
    hours: WeekHours = {d: [] for d in range(7)}
    for rule in filter(None, (r.strip() for r in spec.split(";"))):
        m = _RULE.match(rule)
        if not m or not (m["days"] or m["times"]):
            raise ValueError(
                f"opening-hours rule outside the supported subset: {rule!r}"
            )
        days = _days(m["days"]) if m["days"] else list(range(7))
        times = (m["times"] or "").lower()
        windows = (
            []
            if times in ("off", "closed")
            else [parse_window(w.replace(" ", "")) for w in times.split(",")]
        )
        for d in days:
            hours[d] = list(windows)
    return hours


def _open_windows(when: dt.datetime, hours: WeekHours):
    """The windows that cover ``when``, including yesterday's that run past midnight."""
    minute = as_minutes(when)
    wd = when.weekday()
    for start, end in hours[wd]:
        if start <= minute <= end:
            yield start, end, minute
    for start, end in hours[(wd - 1) % 7]:
        if end > MINUTES_PER_DAY and minute + MINUTES_PER_DAY <= end:
            yield start, end, minute + MINUTES_PER_DAY


def open_at(
    when: dt.datetime,
    opening_hours: str,
    *,
    parser: Callable[[str], WeekHours] = parse_opening_hours,
    closed_on: Callable[[dt.date], bool] | None = None,
    subject: str = "",
    severity: str = ERROR,
) -> Finding:
    """Is a place with ``opening_hours`` open at local time ``when``?

    ``closed_on`` is an optional predicate for exceptional closures (public holidays, a
    seasonal closure); it wins over the weekly hours.

    >>> open_at(dt.datetime(2028, 10, 6, 10, 0), "Mo-Fr 09:00-17:00").outcome
    'met'
    >>> f = open_at(dt.datetime(2028, 10, 8, 10, 0), "Mo-Fr 09:00-17:00")
    >>> f.outcome, f.message
    ('violated', 'closed on Sunday (Mo-Fr 09:00-17:00)')
    >>> open_at(dt.datetime(2028, 10, 6, 10, 0), "PH off; sunrise-sunset").outcome
    'unknown'
    """
    ev = {"when": when.isoformat(), "opening_hours": opening_hours}
    if closed_on is not None and closed_on(when.date()):
        return Finding("open-at", subject, VIOLATED, severity,
                       f"closed on {when.date()} (exceptional closure)",
                       evidence=ev)  # fmt: skip
    try:
        hours = parser(opening_hours)
    except ValueError as e:
        return Finding("open-at", subject, UNKNOWN, WARNING, str(e), evidence=ev)
    for start, end, minute in _open_windows(when, hours):
        return Finding("open-at", subject, MET, severity, "",
                       min(minute - start, end - minute), "minutes", ev)  # fmt: skip
    day = when.strftime("%A")
    if not hours[when.weekday()]:
        msg = f"closed on {day} ({opening_hours})"
    else:
        msg = f"closed at {when:%H:%M} on {day} ({opening_hours})"
    return Finding("open-at", subject, VIOLATED, severity, msg, evidence=ev)


def open_during(
    start: dt.datetime,
    end: dt.datetime,
    opening_hours: str,
    *,
    parser: Callable[[str], WeekHours] = parse_opening_hours,
    closed_on: Callable[[dt.date], bool] | None = None,
    subject: str = "",
    severity: str = ERROR,
) -> Finding:
    """Is the place open for the whole visit ``start`` to ``end`` (same opening window)?

    >>> d = dt.datetime
    >>> open_during(d(2028, 10, 6, 16, 0), d(2028, 10, 6, 18, 0), "Mo-Fr 09:00-17:00").message
    'the visit ends 60 minutes after closing (17:00)'
    """
    first = open_at(start, opening_hours, parser=parser, closed_on=closed_on,
                    subject=subject, severity=severity)  # fmt: skip
    if first.outcome != MET:
        return Finding("open-during", subject, first.outcome, first.severity,
                       first.message, evidence=first.evidence)  # fmt: skip
    hours = parser(opening_hours)
    window = next(_open_windows(start, hours))
    w_start, w_end, minute = window
    visit = int((end - start).total_seconds() // 60)
    over = minute + visit - w_end
    ev = {**first.evidence, "end": end.isoformat()}
    if over > 0:
        closing = f"{(w_end // 60) % 24:02d}:{w_end % 60:02d}"
        return Finding("open-during", subject, VIOLATED, severity,
                       f"the visit ends {over} minutes after closing ({closing})",
                       -over, "minutes", ev)  # fmt: skip
    return Finding("open-during", subject, MET, severity, "", -over, "minutes", ev)

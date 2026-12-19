# SPDX-License-Identifier: MIT
"""Give every item of a draft itinerary a date, and say where each date came from.

A draft is an ordered list of lines. A line with a ``heading`` is a day heading: it sets the
current day. Any other line is an item, dated by the first of these that applies:

1. its own ``date``;
2. its ``day`` number, counted from the trip's start (Day 1 = start);
3. its ``when`` text, read by :func:`whenwhere.reading.read_date`, or a relative phrase
   ("next day", "the following day", "le lendemain", "am nächsten Tag", ...);
4. the current heading's date;
5. otherwise it is *proposed*: the previous dated item's day, or the trip's start, and
   flagged so it is checked like the rest and confirmed by a person.

:func:`complete_dates` returns the dated lines and one :class:`~whenwhere.Finding` per item
(``met`` when the date was read, ``unknown`` when it was proposed or ambiguous), so a caller
can measure completeness and list what needs asking.

>>> draft = [
...     {"heading": "Day 1 - Harbour"},
...     {"text": "Ferry to the island"},
...     {"text": "Lighthouse walk", "when": "the next day"},
...     {"heading": "Fri 6 Oct"},
...     {"text": "Market"},
...     {"text": "Concert", "day": 5},
... ]
>>> lines, findings = complete_dates(draft, start="2028-10-04", end="2028-10-09")
>>> [(ln.get("text", ln.get("heading")), ln["date"], ln["date_basis"]) for ln in lines]  # doctest: +NORMALIZE_WHITESPACE
[('Day 1 - Harbour', '2028-10-04', 'day 1 of the trip'),
 ('Ferry to the island', '2028-10-04', 'under its heading'),
 ('Lighthouse walk', '2028-10-05', 'the day after the previous item'),
 ('Fri 6 Oct', '2028-10-06', 'year from the trip'),
 ('Market', '2028-10-06', 'under its heading'),
 ('Concert', '2028-10-08', 'day 5 of the trip')]
>>> completeness(findings)
1.0
"""

from __future__ import annotations

import datetime as dt
import re
from collections.abc import Iterable, Mapping

from whenwhere.base import INFO, MET, UNKNOWN, WARNING, Finding
from whenwhere.dates import as_date
from whenwhere.headings import day_heading
from whenwhere.reading import read_date

#: Phrases meaning "the day after the previous item", in the reader's six languages.
DFLT_NEXT_DAY = (
    r"\bnext day\b", r"\bthe following day\b", r"\bthe day after\b",
    r"\bnächsten tag\b", r"\bfolgetag\b", r"\blendemain\b", r"\bjour suivant\b",
    r"\bgiorno dopo\b", r"\bgiorno seguente\b", r"\bdía siguiente\b", r"\bdia seguinte\b",
)  # fmt: skip


def _heading_date(text: str, *, start, end, after, day_numbers: bool):
    if day_numbers and start is not None:
        h = day_heading(text)
        if h and "day" in h:
            return (
                as_date(start) + dt.timedelta(days=h["day"] - 1),
                f"day {h['day']} of the trip",
                [],
            )
    r = read_date(text, start=start, end=end, after=after)
    return r["date"], r["basis"], r["readings"]


def complete_dates(
    lines: Iterable[Mapping],
    *,
    start,
    end=None,
    next_day: Iterable[str] = DFLT_NEXT_DAY,
    day_numbers: bool = True,
) -> tuple[list[dict], list[Finding]]:
    """Date every line of a draft; see the module docstring for the order of rules.

    Returns ``(lines, findings)``: each line copied with ``date`` (ISO or None),
    ``date_basis`` and ``proposed``; one finding per item (headings are not items).
    """
    start = as_date(start)
    end = as_date(end) if end is not None else None
    next_day_re = re.compile("|".join(next_day), re.IGNORECASE)
    current = previous = None
    out: list[dict] = []
    findings: list[Finding] = []
    for i, src in enumerate(lines):
        line = dict(src)
        subject = f"item {line.get('id', i + 1)}"
        readings: list = []
        if "heading" in line:
            date, basis, readings = _heading_date(
                line["heading"],
                start=start,
                end=end,
                after=previous,
                day_numbers=day_numbers,
            )
            current = date or current
            line.update(
                date=date and date.isoformat(), date_basis=basis, proposed=False
            )
            if date:
                previous = date
            out.append(line)
            continue
        date, basis, proposed = None, "", False
        if line.get("date"):
            date, basis = as_date(line["date"]), "given"
        elif line.get("day") is not None:
            date, basis = (
                start + dt.timedelta(days=int(line["day"]) - 1),
                f"day {line['day']} of the trip",
            )
        elif line.get("when") and next_day_re.search(line["when"]) and previous:
            date, basis = (
                previous + dt.timedelta(days=1),
                "the day after the previous item",
            )
        elif line.get("when"):
            r = read_date(line["when"], start=start, end=end, after=previous)
            date, basis, readings = r["date"], r["basis"], r["readings"]
        if date is None and current is not None:
            date, basis = current, "under its heading"
        if date is None:
            date = previous or start
            basis = ("proposed: same day as the previous item" if previous
                     else "proposed: the trip's first day") + (f" ({basis})" if basis else "")  # fmt: skip
            proposed = True
        line.update(date=date.isoformat(), date_basis=basis, proposed=proposed)
        if readings:
            line["date_readings"] = readings
        previous = date
        out.append(line)
        findings.append(
            Finding(
                "date-complete",
                subject,
                UNKNOWN if proposed else MET,
                severity=WARNING if proposed else INFO,
                message=f"{date.isoformat()}: {basis}",
                evidence={
                    "date": date.isoformat(),
                    "basis": basis,
                    "readings": readings,
                },
            )  # fmt: skip
        )
    return out, findings


def completeness(findings: Iterable[Finding]) -> float:
    """The share of items whose date was read rather than proposed (1.0 with no items).

    >>> completeness([Finding("date-complete", "a", "met"), Finding("date-complete", "b", "unknown")])
    0.5
    """
    fs = [f for f in findings if f.check == "date-complete"]
    return sum(f.outcome == MET for f in fs) / len(fs) if fs else 1.0

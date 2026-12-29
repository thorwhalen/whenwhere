# SPDX-License-Identifier: MIT
"""Give every item of a draft itinerary a date, and say where each date came from.

A draft is an ordered list of lines. A line with a ``heading`` is a day heading: it sets the
current day. Any other line is an item, dated by the first of these that applies:

1. its own ``date``;
2. its ``day`` number, counted from the trip's start (Day 1 = start);
3. its ``when`` text, read by :func:`whenwhere.reading.read_date`, or a relative phrase
   ("next day", "the following day", "le lendemain", "am nächsten Tag", ...);
4. the current heading's date, unless its ``when`` counts from something it names ("the day
   after the concert", "le lendemain du concert"): neither the previous item nor the heading
   is known to be that;
5. an *inferred* date: the line's ``inferred`` record, or what the ``infer`` callable returns
   (the seam for a language model, asked only here, where a date is expected and no rule
   found one). The record names the date or an anchor and an offset ("the day after the
   concert": ``{"anchor": "concert", "offset_days": 1}``), plus the ``reason`` and the
   ``evidence`` (the words it rests on); code, not the model, computes the date from the
   anchor's date;
6. otherwise it is *proposed*: the previous dated item's day, or the trip's start.

Every dated line says where its date came from: ``date_source`` is one of
:data:`DATE_SOURCES`, ``date_basis`` says why in words, and ``date_confirmed`` is true only
when a person confirmed it. An inferred or proposed date stays an ``unknown`` finding until it
is confirmed, so it is checked like the rest and never passes for a date read from the text.
:func:`complete_dates` returns the dated lines and one :class:`~whenwhere.Finding` per item, so
a caller can measure completeness (:func:`completeness`) and list what needs asking.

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
from collections.abc import Callable, Iterable, Mapping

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

_ARTICLE = r"(?:il|lo|la|le|i|gli|un|una)\s+(?!\d)|(?:l|un)['’]"
#: Phrases that count a day from something they name, which has to be found first: "the day
#: after the concert", not "the day after, we rest" or "the day after at 10".
DFLT_ANCHORED_DAY = (
    r"\bthe day (?:after|before)\s+(?!(?:at|in|on|around|from|early|late|by|with|for|to)\b)[^\W\d]",
    r"\blendemain\s+(?:de\b|du\b|des\b|d['’])",
    r"\bgiorno dopo\s+(?:" + _ARTICLE + r")",
    r"\bdía siguiente\s+(?:del?\b|al\b|a\s+(?!las?\s+\d))",
    r"\bdia seguinte\s+(?:ao|à|do|da)\b",
    r"\bnächsten tag nach\b|\btag nach\s+(?:dem|der|den|einem|einer)\b",
)

#: Where an item's date came from, from strongest to weakest.
DATE_SOURCES = (
    "given",
    "day-number",
    "read",
    "relative",
    "heading",
    "inferred",
    "proposed",
)
#: Sources whose date is read from the text; the others need a person's confirmation.
READ_SOURCES = frozenset({"given", "day-number", "read", "relative", "heading"})


def _resolve_inferred(rec: Mapping, dated: list[dict]):
    """``(date, basis)`` from an inferred record, or ``(None, why)``."""
    if rec.get("date"):
        return as_date(rec["date"]), rec.get("reason", "inferred")
    anchor = str(rec.get("anchor") or "").casefold()
    if not anchor:
        return None, "inferred record names no date and no anchor"
    for ln in reversed(dated):
        names = [str(ln.get(k, "")).casefold() for k in ("id", "text", "title")]
        if ln.get("date") and any(
            anchor == n or (len(anchor) > 2 and anchor in n) for n in names
        ):
            d = as_date(ln["date"]) + dt.timedelta(days=int(rec.get("offset_days", 0)))
            return d, rec.get(
                "reason", f"{rec.get('offset_days', 0):+d} day(s) from {anchor!r}"
            )
    return None, f"anchor {anchor!r} not found among the dated items"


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
    anchored_day: Iterable[str] = DFLT_ANCHORED_DAY,
    day_numbers: bool = True,
    infer: Callable[[Mapping, list[dict]], Mapping | None] | None = None,
) -> tuple[list[dict], list[Finding]]:
    """Date every line of a draft; see the module docstring for the order of rules.

    Returns ``(lines, findings)``: each line copied with ``date`` (ISO or None),
    ``date_source``, ``date_basis``, ``date_confirmed`` and ``proposed``; one finding per item
    (headings are not items). ``infer(line, dated_so_far)`` is asked only for an item no rule
    dated, and returns an inferred record or None.

    >>> draft = [{"id": "c", "text": "Concert", "date": "2028-10-05"},
    ...          {"id": "w", "text": "Lighthouse walk"}]
    >>> ask = lambda line, dated: {"anchor": "concert", "offset_days": 1,
    ...     "reason": "the day after the concert", "evidence": "the morning after the concert"}
    >>> lines, fs = complete_dates(draft, start="2028-10-04", infer=ask)
    >>> lines[1]["date"], lines[1]["date_source"], lines[1]["date_confirmed"], fs[1].outcome
    ('2028-10-06', 'inferred', False, 'unknown')
    >>> lines, fs = complete_dates([draft[0], {**draft[1], "inferred": ask(0, 0), "date_confirmed": True}],
    ...                            start="2028-10-04")
    >>> fs[1].outcome
    'met'
    """
    start = as_date(start)
    end = as_date(end) if end is not None else None
    next_day_re = re.compile("|".join(next_day), re.IGNORECASE)
    anchored = [re.compile(rx, re.IGNORECASE) for rx in anchored_day]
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
        date, basis, source = None, "", None
        when = line.get("when") or ""
        named = any(rx.search(when) for rx in anchored)  # "the day after the concert"
        if line.get("date"):
            date, basis, source = as_date(line["date"]), "given", "given"
        elif line.get("day") is not None:
            date = start + dt.timedelta(days=int(line["day"]) - 1)
            basis, source = f"day {line['day']} of the trip", "day-number"
        elif next_day_re.search(when) and previous and not named:
            date = previous + dt.timedelta(days=1)
            basis, source = "the day after the previous item", "relative"
        elif when:
            r = read_date(when, start=start, end=end, after=previous)
            date, basis, readings = r["date"], r["basis"], r["readings"]
            source = "read" if date else None
            if date is None and named:
                basis = f"{when!r} counts from something it names"
        if date is None and current is not None and not named:
            date, basis, source = current, "under its heading", "heading"
        if date is None:
            rec = line.get("inferred") or (infer(line, out) if infer else None)
            if rec:
                date, why = _resolve_inferred(rec, out)
                if date is not None:
                    basis, source = why, "inferred"
                    line["inferred"] = dict(rec)
                else:
                    basis = why
        if date is None:
            date = previous or start
            basis = ("same day as the previous item" if previous
                     else "the trip's first day") + (f" ({basis})" if basis else "")  # fmt: skip
            source = "proposed"
        confirmed = source in READ_SOURCES or bool(line.get("date_confirmed"))
        line.update(date=date.isoformat(), date_basis=basis, date_source=source,
                    date_confirmed=confirmed, proposed=source == "proposed")  # fmt: skip
        if readings:
            line["date_readings"] = readings
        previous = date
        out.append(line)
        evidence = {"date": date.isoformat(), "source": source, "basis": basis,
                    "confirmed": confirmed, "readings": readings}  # fmt: skip
        if source == "inferred":
            evidence["inferred"] = line["inferred"]
        findings.append(
            Finding(
                "date-complete",
                subject,
                MET if confirmed else UNKNOWN,
                severity=INFO if confirmed else WARNING,
                message=f"{date.isoformat()} ({source}): {basis}",
                evidence=evidence,
            )  # fmt: skip
        )
    return out, findings


def completeness(findings: Iterable[Finding]) -> float:
    """The share of items whose date was read or confirmed (1.0 with no items).

    >>> completeness([Finding("date-complete", "a", "met"), Finding("date-complete", "b", "unknown")])
    0.5
    """
    fs = [f for f in findings if f.check == "date-complete"]
    return sum(f.outcome == MET for f in fs) / len(fs) if fs else 1.0

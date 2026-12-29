# SPDX-License-Identifier: MIT
"""Give every item of a draft itinerary a date, and say where each date came from.

A draft is an ordered list of lines. A line with a ``heading`` is a day heading: it sets the
current day. Any other line is an item, dated by the first of these that applies:

1. its own ``date``;
2. its ``day`` number, counted from the trip's start (Day 1 = start);
3. its ``when`` text, read by :func:`whenwhere.reading.read_date`, or a relative phrase
   ("next day", "the following day", "le lendemain", "am nächsten Tag", ...). A phrase that
   counts from something it names ("the day after the concert") is not the day after the
   previous item, nor its heading's day: it goes to rule 5, then to the dated item of that
   name, and waits for a person, unless a date written before it says the same day;
4. the current heading's date;
5. an *inferred* date: the line's ``inferred`` record, or what the ``infer`` callable returns
   (the seam for a language model, asked only here, where a date is expected and no rule
   found one). The record names the date or an anchor and an offset ("the day after the
   concert": ``{"anchor": "concert", "offset_days": 1}``), plus the ``reason`` and the
   ``evidence`` (the words it rests on); code, not the model, computes the date from the
   anchor's date;
6. otherwise it is *proposed*: the previous dated item's day, or the trip's start. "Next
   day" after an item whose own date is not confirmed is proposed too.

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

#: What may follow "the day after" and names nothing to count from: "at 10", or a time of day
#: or a meal with nothing after it but a time ("breakfast", not "the dinner party").
_NO_ANCHOR = (
    r"(?!\s*(?:(?:at|in|on|around|from|by|with|for|to|until|and|or)\b|"
    r"\d{1,2}\s*(?::\d\d|h\b|h\d|uhr|am\b|pm\b|o['’]clock|\.\d\d\s*(?:uhr|h\b|am\b|pm\b))|"
    r"(?:the\s+)?(?:that|this|early|late|breakfast|brunch|lunch|dinner|supper|morning|noon|"
    r"afternoon|evening|night|midnight|bonne heure|matin|midi|après-midi|soir|minuit|"
    r"petit[ -]déjeuner|déjeuner|dîner|mattin[oa]|mezzogiorno|pomeriggio|sera|mezzanotte|alba|"
    r"colazione|pranzo|cena|mediodía|amanecer|atardecer|anochecer|medianoche|una|mañana|tarde|"
    r"noche|desayuno|comida|almuerzo|manhã|meio-dia|noite|meia-noite|almoço|jantar|frühstück|"
    r"mittag|mittagessen|abendessen|mitternacht)"
    r"\s*(?:$|[,;.:!?()\n]|(?:at|à|um|gegen|alle|a las|às)\s+\d)))"
)
#: Phrases that count from something they name, with the days they add: the pattern ends
#: where the name starts. "the day after the concert", not "the day after, we rest".
DFLT_ANCHORED_DAY = {
    r"\b(?:(?:the|next|following) ){1,3}day after\s+(?=[\w\"“'‘«])": 1,
    r"\bthe day before\s+(?=[\w\"“'‘«])": -1,
    r"\blendemain\s+(?:de la\b|de l['’]|du\b|des\b|de\b|d['’])": 1,
    r"\bjour suivant\s+(?:les?\b|la\b|l['’]|notre\b)": 1,
    r"\bsurlendemain\s+(?:de la\b|de l['’]|du\b|des\b|de\b|d['’])": 2,
    r"\bveille\s+(?:de la\b|de l['’]|du\b|des\b|de\b|d['’])": -1,
    r"\bgiorno (?:dopo|seguente|successivo)\s+"
    r"(?:(?:il|lo|la|i|gli|le|al|allo|alla|del|dello|della)\b|(?:l|un|all|dell)['’])": 1,
    r"\bdía (?:siguiente|después)\s+(?:del\b|de la\b|de\b|al\b|a la\b)": 1,
    r"\bdia (?:seguinte|depois)\s+(?:ao|à|do|da)\b": 1,
    r"\btag nach\s+(?:de[mrn]|eine[mr]|unsere[mrn]|unserem|ihre[mr]|meine[mr])\b": 1,
    r"\bfolgetag\s+(?:des|der)\b": 1,
}  # fmt: skip
_DETERMINER = re.compile(
    r"(?:the|our|my|his|her|their|your|an?|el|la|le|il|lo)\s+", re.IGNORECASE
)
#: Where the name ends: "the concert at the opera", "the concert, early".
_NAME_END = re.compile(
    r"[,;:.!?()|\n\"”»]|\s(?:at|in|on|en|à|au|im|am|a|no|na|em|sur|from)\s",
    re.IGNORECASE,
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


def _anchored(when: str, phrases):
    """``(days, before, name)`` when ``when`` counts from something it names, else None: "8
    May, the day after the concert" is ``(1, "8 May, ", "the concert")``."""
    for rx, days in phrases:
        if m := rx.search(when):
            return days, when[: m.start()], when[m.end() :].strip()
    return None


def _from_name(days: int, name: str, dated: list[dict], **window) -> dict | None:
    """The inferred record for a day counted from ``name``: from the date it holds ("the 10
    May concert"), else from the dated item of that name."""
    why = f"{days:+d} day(s) from {name!r}"
    if date := read_date(name, **window)["date"]:
        date += dt.timedelta(days=days)
        return {"date": date.isoformat(), "reason": why}
    name = _DETERMINER.sub("", name.lstrip("\"“'‘« "), count=1)
    anchor = _NAME_END.split(name, maxsplit=1)[0].strip(" '’")
    rec = {"anchor": anchor, "offset_days": days, "reason": why}
    return rec if _resolve_inferred(rec, dated)[0] else None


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
    anchored_day: Mapping[str, int] = DFLT_ANCHORED_DAY,
    day_numbers: bool = True,
    infer: Callable[[Mapping, list[dict]], Mapping | None] | None = None,
) -> tuple[list[dict], list[Finding]]:
    """Date every line of a draft; see the module docstring for the order of rules.

    Returns ``(lines, findings)``: each line copied with ``date`` (ISO or None),
    ``date_source``, ``date_basis``, ``date_confirmed`` and ``proposed``; one finding per item
    (headings are not items). ``infer(line, dated_so_far)`` is asked only for an item no rule
    dated, and returns an inferred record or None. ``anchored_day`` maps the phrases that
    count from something they name to the days they add, and goes before ``next_day``; pass
    ``{}`` to read each "the day after" as the day after the previous item.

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
    phrases = [
        (re.compile(rx + _NO_ANCHOR, re.IGNORECASE), days)
        for rx, days in anchored_day.items()
    ]
    current = previous = None
    sure = True  # the date of the previous item needs no confirmation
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
                previous, sure = date, True
            out.append(line)
            continue
        date, basis, source, named = None, "", None, None
        if line.get("date"):
            date, basis, source = as_date(line["date"]), "given", "given"
        elif line.get("day") is not None:
            date = start + dt.timedelta(days=int(line["day"]) - 1)
            basis, source = f"day {line['day']} of the trip", "day-number"
        elif line.get("when"):
            when = line["when"]
            named = _anchored(when, phrases)  # "the day after the concert"
            window = {"start": start, "end": end, "after": previous}
            if not named and previous and next_day_re.search(when):
                date = previous + dt.timedelta(days=1)
                basis, source = "the day after the previous item", "relative"
                if not sure:
                    basis, source = f"{basis}, itself not confirmed", "proposed"
            else:
                written = named[1] if named else when
                r = read_date(written, **window)
                date, basis, readings = r["date"], r["basis"], r["readings"]
                source = "read" if date else None
                if named:
                    counted = _from_name(named[0], named[2], out, **window)
                    said = date  # "Concert 9 May; the day after the concert": the concert's
                    if date and not (
                        counted and _resolve_inferred(counted, out)[0] == date
                    ):
                        date = source = None
        if date is None and current is not None and not named:
            date, basis, source = current, "under its heading", "heading"
        if date is None:
            rec = line.get("inferred") or (infer(line, out) if infer else None)
            rec = rec or (named and counted)
            if rec:
                date, why = _resolve_inferred(rec, out)
                if date is not None:
                    basis, source = why, "inferred"
                    line["inferred"] = dict(rec)
                else:
                    basis = why
        if date is None and named and said:
            date, source = said, "proposed"
            basis = f"written beside {named[2]!r}, which is not found"
        if date is None and named and previous:
            date = previous + dt.timedelta(days=named[0])
            basis = f"{named[0]:+d} day(s) from the previous item: {named[2]!r} is not found"
            source = "proposed"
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
        previous, sure = date, confirmed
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

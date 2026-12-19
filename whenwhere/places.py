# SPDX-License-Identifier: MIT
"""Place names: one place under its local and English names, and the airports that serve it.

Lookups a model should not do from memory (a wrong spelling or a forgotten airport code
silently finds nothing), kept as data:

- :func:`same_place` gives every name of a place, folded: ``same_place("München")`` holds
  ``"munich"``. The groups are hand-kept in ``data/place_aliases.json``.
- :func:`airport_codes` gives the IATA codes of the airports with scheduled service that
  serve a place: ``airport_codes("Munich") == ("MUC",)``. The table, ``data/airports.json``,
  is built from OurAirports (public domain) by ``python -m whenwhere.places build airports.csv``.
- :data:`AIRPORT_WORDS` is "airport" in the languages a booking is likely written in, and
  :func:`airport_terms` is everything that may name a place's airport in free text.

Every comparison goes through :func:`fold` (case, accents, spacing).

>>> sorted(same_place("Nürnberg"))
['nuernberg', 'nuremberg', 'nurnberg']
>>> airport_codes("München")
('MUC',)
>>> "flughafen" in AIRPORT_WORDS
True
"""

from __future__ import annotations

import csv
import json
import re
import unicodedata
from collections.abc import Iterable
from functools import cache
from pathlib import Path

__all__ = [
    "AIRPORT_WORDS",
    "airport_codes",
    "airport_terms",
    "build_airports",
    "fold",
    "same_place",
]

DATA_DIR = Path(__file__).parent / "data"
PLACE_ALIASES_FILE = DATA_DIR / "place_aliases.json"
AIRPORTS_FILE = DATA_DIR / "airports.json"

#: "Airport", folded, in the languages a booking is likely written in.
AIRPORT_WORDS: frozenset[str] = frozenset(
    {
        "airport",
        "aeroport",
        "aeropuerto",
        "aeroporto",
        "aerodromo",
        "flughafen",
        "flugplatz",
        "luchthaven",
        "lufthavn",
        "flygplats",
        "lentoasema",
        "flugvollur",
        "lotnisko",
        "letiste",
        "letisko",
        "repuloter",
        "aerodrom",
        "zracna luka",
        "aeroportul",
        "havalimani",
        "havaalani",
        "aerodromio",
    }
)
#: The OurAirports kinds kept, and only those with scheduled service and an IATA code.
AIRPORT_TYPES = ("large_airport", "medium_airport")


def fold(text: str | None) -> str:
    """Lower case, accents off, spacing collapsed: the one comparison every lookup here uses."""
    decomposed = unicodedata.normalize("NFKD", str(text or ""))
    bare = "".join(c for c in decomposed if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", bare.casefold()).strip()


@cache
def _alias_groups() -> dict[str, frozenset[str]]:
    out: dict[str, frozenset[str]] = {}
    for group in json.loads(PLACE_ALIASES_FILE.read_text(encoding="utf-8"))["groups"]:
        names = frozenset(fold(n) for n in group)
        for n in names:
            out[n] = out.get(n, frozenset()) | names
    return out


def same_place(name: str) -> frozenset[str]:
    """Every folded name of the place ``name`` names (itself at least)."""
    f = fold(name)
    return _alias_groups().get(f, frozenset()) | {f}


def _municipality_names(municipality: str) -> set[str]:
    """``"Paris (Roissy-en-France, Val-d'Oise)"`` -> paris, roissy-en-france, val-d'oise."""
    base, _, inside = municipality.partition("(")
    return {
        fold(base),
        *(
            fold(s)
            for s in inside.rstrip(")").split(",")
            if not re.fullmatch(r"\s*[A-Z]{2}\s*", s)
        ),
    }


def _leading_place(name: str, known: set[str]) -> set[str]:
    """The place a name starts with, when it is a known place: "Milan Malpensa ..." -> milan."""
    words = re.split(r"[\s\-]+", fold(name))
    return {w for w in (" ".join(words[:2]), words[0]) if w in known}


@cache
def _airports() -> tuple[tuple, dict[str, list[int]]]:
    rows = json.loads(AIRPORTS_FILE.read_text(encoding="utf-8"))["airports"]
    known = {n for r in rows for n in _municipality_names(r[2])} | set(_alias_groups())
    index: dict[str, list[int]] = {}
    for i, (_code, name, municipality, _country, _kind, served) in enumerate(rows):
        places = _municipality_names(municipality) | {fold(s) for s in served}
        places |= {w for n in (name, *served) for w in _leading_place(n, known)}
        for place in places - {""}:
            index.setdefault(place, []).append(i)
    return tuple(rows), index


def airport_codes(place: str, *, country: str | None = None) -> tuple[str, ...]:
    """IATA codes of the scheduled airports serving ``place`` (any of its names), large ones first;
    only those in ``country`` (ISO 3166 alpha-2) when given.

    >>> airport_codes("Milan")
    ('BGY', 'LIN', 'MXP')
    >>> airport_codes("Rome", country="IT")
    ('CIA', 'FCO')
    """
    rows, index = _airports()
    hits = {i for n in same_place(place) for i in index.get(n, ())}
    picked = [rows[i] for i in hits if country is None or rows[i][3] == country.upper()]
    return tuple(
        r[0] for r in sorted(picked, key=lambda r: (r[4] != "large_airport", r[0]))
    )


def airport_terms(place: str, *, country: str | None = None) -> tuple[str, ...]:
    """What may name ``place``'s airport in free text: its IATA codes, then the airport words."""
    return (*airport_codes(place, country=country), *sorted(AIRPORT_WORDS))


def build_airports(
    csv_path: str | Path, *, types: Iterable[str] = AIRPORT_TYPES
) -> list[list]:
    """The rows of ``data/airports.json`` from OurAirports' ``airports.csv``:
    ``[iata, name, municipality, iso_country, type, other places it serves]``.

    "Other places" are the keywords OurAirports gives that are not codes (Malpensa's "Milano").
    """
    types = set(types)
    out = []
    with open(csv_path, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            code = (r.get("iata_code") or "").strip()
            if (
                r["type"] not in types
                or r.get("scheduled_service") != "yes"
                or not re.fullmatch(r"[A-Z]{3}", code)
            ):
                continue
            served = sorted(
                {
                    k.strip()
                    for k in (r.get("keywords") or "").split(",")
                    if len(k.strip()) > 3 and not k.strip().isupper()
                }
            )
            out.append(
                [
                    code,
                    r["name"],
                    r["municipality"],
                    r["iso_country"],
                    r["type"],
                    served,
                ]
            )
    return sorted(out)


def main(argv: list[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser(
        prog="python -m whenwhere.places", description="Rebuild the airport table."
    )
    ap.add_argument("command", choices=["build"])
    ap.add_argument(
        "csv", help="OurAirports' airports.csv (https://ourairports.com/data/)"
    )
    args = ap.parse_args(argv)
    rows = build_airports(args.csv)
    AIRPORTS_FILE.write_text(
        json.dumps(
            {
                "source": "OurAirports airports.csv (public domain), large and medium airports with scheduled service",
                "fields": [
                    "iata",
                    "name",
                    "municipality",
                    "iso_country",
                    "type",
                    "also_serves",
                ],
                "airports": rows,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"{len(rows):,} airports written to {AIRPORTS_FILE.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

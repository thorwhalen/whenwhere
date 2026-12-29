# SPDX-License-Identifier: MIT
"""Month and weekday names in several languages, as numbers.

:func:`month_number` and :func:`weekday_number` read full names and the usual abbreviations
(with or without a final dot) in English, German, French, Italian, Spanish and Portuguese,
ignoring case and accents. A word that means two different things across the supported
languages is not guessed: it returns ``None`` (see :func:`ambiguous_words`). One that is a
month in some languages and a weekday in others ("mar": March, or the short form of mardi,
martedì, martes) is in both tables, and only the words around it settle which it is
(:data:`MONTH_OR_WEEKDAY`).

>>> month_number("März"), month_number("août"), month_number("Sept."), month_number("dic")
(3, 8, 9, 12)
>>> weekday_number("Donnerstag"), weekday_number("mercredi"), weekday_number("sáb.")
(3, 2, 5)
>>> month_number("Marigold") is None
True
"""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable

LANGUAGES = ("en", "de", "fr", "it", "es", "pt")

#: Month names per language, January first. Each entry: full name, then abbreviations.
MONTHS: dict[str, tuple[tuple[str, ...], ...]] = {
    "en": (
        ("january", "jan"), ("february", "feb"), ("march", "mar"), ("april", "apr"),
        ("may",), ("june", "jun"), ("july", "jul"), ("august", "aug"),
        ("september", "sep", "sept"), ("october", "oct"), ("november", "nov"),
        ("december", "dec"),
    ),
    "de": (
        ("januar", "jan", "jänner", "jän"), ("februar", "feb"), ("märz", "mär", "mrz"),
        ("april", "apr"), ("mai",), ("juni", "jun"), ("juli", "jul"), ("august", "aug"),
        ("september", "sep", "sept"), ("oktober", "okt"), ("november", "nov"),
        ("dezember", "dez"),
    ),
    "fr": (
        ("janvier", "janv"), ("février", "févr", "fév"), ("mars",), ("avril", "avr"),
        ("mai",), ("juin",), ("juillet", "juil"), ("août",),
        ("septembre", "sept"), ("octobre", "oct"), ("novembre", "nov"),
        ("décembre", "déc"),
    ),
    "it": (
        ("gennaio", "gen"), ("febbraio", "feb"), ("marzo", "mar"), ("aprile", "apr"),
        ("maggio", "mag"), ("giugno", "giu"), ("luglio", "lug"), ("agosto", "ago"),
        ("settembre", "set"), ("ottobre", "ott"), ("novembre", "nov"),
        ("dicembre", "dic"),
    ),
    "es": (
        ("enero", "ene"), ("febrero", "feb"), ("marzo", "mar"), ("abril", "abr"),
        ("mayo", "may"), ("junio", "jun"), ("julio", "jul"), ("agosto", "ago"),
        ("septiembre", "setiembre", "sep", "sept"), ("octubre", "oct"),
        ("noviembre", "nov"), ("diciembre", "dic"),
    ),
    "pt": (
        ("janeiro", "jan"), ("fevereiro", "fev"), ("março", "mar"), ("abril", "abr"),
        ("maio", "mai"), ("junho", "jun"), ("julho", "jul"), ("agosto", "ago"),
        ("setembro", "set"), ("outubro", "out"), ("novembro", "nov"),
        ("dezembro", "dez"),
    ),
}  # fmt: skip

#: Weekday names per language, Monday first. Two-letter abbreviations are left out: too
#: many are ordinary words ("do", "so", "mi").
WEEKDAYS: dict[str, tuple[tuple[str, ...], ...]] = {
    "en": (
        ("monday", "mon"), ("tuesday", "tue", "tues"), ("wednesday", "wed"),
        ("thursday", "thu", "thur", "thurs"), ("friday", "fri"), ("saturday", "sat"),
        ("sunday", "sun"),
    ),
    "de": (
        ("montag",), ("dienstag",), ("mittwoch",), ("donnerstag",), ("freitag",),
        ("samstag", "sonnabend"), ("sonntag",),
    ),
    "fr": (
        ("lundi", "lun"), ("mardi", "mar"), ("mercredi", "mer"), ("jeudi", "jeu"),
        ("vendredi", "ven"), ("samedi", "sam"), ("dimanche", "dim"),
    ),
    "it": (
        ("lunedì", "lun"), ("martedì", "mar"), ("mercoledì", "mer"), ("giovedì", "gio"),
        ("venerdì", "ven"), ("sabato", "sab"), ("domenica", "dom"),
    ),
    "es": (
        ("lunes", "lun"), ("martes", "mar"), ("miércoles", "mié"), ("jueves", "jue"),
        ("viernes", "vie"), ("sábado", "sáb"), ("domingo", "dom"),
    ),
    "pt": (
        ("segunda-feira", "segunda", "seg"), ("terça-feira", "terça", "ter"),
        ("quarta-feira", "quarta", "qua"), ("quinta-feira", "quinta", "qui"),
        ("sexta-feira", "sexta", "sex"), ("sábado", "sáb"), ("domingo", "dom"),
    ),
}  # fmt: skip


def normalize(word: str) -> str:
    """Lowercase, accents stripped, a final dot dropped: the key names are looked up by.

    >>> normalize(" Févr. "), normalize("MÄRZ")
    ('fevr', 'marz')
    """
    word = word.strip().rstrip(".").casefold()
    decomposed = unicodedata.normalize("NFKD", word)
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def _index(table, languages: Iterable[str]) -> tuple[dict[str, int], set[str]]:
    found: dict[str, set[int]] = {}
    for lang in languages:
        for number, names in enumerate(table[lang]):
            for name in names:
                found.setdefault(normalize(name), set()).add(number)
    index = {w: next(iter(ns)) for w, ns in found.items() if len(ns) == 1}
    return index, {w for w, ns in found.items() if len(ns) > 1}


_MONTH_INDEX, _MONTH_CLASHES = _index(MONTHS, LANGUAGES)
_WEEKDAY_INDEX, _WEEKDAY_CLASHES = _index(WEEKDAYS, LANGUAGES)

#: Normalized words that name a month in one language and a weekday in another.
MONTH_OR_WEEKDAY = frozenset(set(_MONTH_INDEX) & set(_WEEKDAY_INDEX))


def month_number(word: str, *, languages: Iterable[str] | None = None) -> int | None:
    """The month (1-12) a name or abbreviation means, or None when unknown or ambiguous.

    >>> month_number("ottobre"), month_number("Dez."), month_number("mayo")
    (10, 12, 5)
    """
    index = _MONTH_INDEX if languages is None else _index(MONTHS, languages)[0]
    n = index.get(normalize(word))
    return None if n is None else n + 1


def weekday_number(word: str, *, languages: Iterable[str] | None = None) -> int | None:
    """The weekday (0 = Monday) a name or abbreviation means, or None.

    >>> weekday_number("Tues"), weekday_number("domingo"), weekday_number("quinta-feira")
    (1, 6, 3)
    """
    index = _WEEKDAY_INDEX if languages is None else _index(WEEKDAYS, languages)[0]
    return index.get(normalize(word))


def ambiguous_words() -> dict[str, set[str]]:
    """Words that mean different months, or different weekdays, across the languages.

    >>> ambiguous_words()["months"] == set()
    True
    """
    return {"months": set(_MONTH_CLASHES), "weekdays": set(_WEEKDAY_CLASHES)}


def month_words() -> list[str]:
    """Every normalized month word, longest first (for building a regex)."""
    return sorted(_MONTH_INDEX, key=len, reverse=True)


def weekday_words() -> list[str]:
    """Every normalized weekday word, longest first."""
    return sorted(_WEEKDAY_INDEX, key=len, reverse=True)

# whenwhere.places

Place names: one place under its local and English names, and the airports that serve it.

Lookups a model should not do from memory (a wrong spelling or a forgotten airport code
silently finds nothing), kept as data:

- [`same_place()`](#whenwhere.places.same_place) gives every name of a place, folded: `same_place("München")` holds
  `"munich"`. The groups are hand-kept in `data/place_aliases.json`.
- [`airport_codes()`](#whenwhere.places.airport_codes) gives the IATA codes of the airports with scheduled service that
  serve a place: `airport_codes("Munich") == ("MUC",)`. The table, `data/airports.json`,
  is built from OurAirports (public domain) by `python -m whenwhere.places build airports.csv`.
- [`AIRPORT_WORDS`](#whenwhere.places.AIRPORT_WORDS) is “airport” in the languages a booking is likely written in, and
  [`airport_terms()`](#whenwhere.places.airport_terms) is everything that may name a place’s airport in free text.

Every comparison goes through [`fold()`](#whenwhere.places.fold) (case, accents, spacing).

```pycon
>>> sorted(same_place("Nürnberg"))
['nuernberg', 'nuremberg', 'nurnberg']
>>> airport_codes("München")
('MUC',)
>>> "flughafen" in AIRPORT_WORDS
True
```

### Module Attributes

| [`AIRPORT_WORDS`](#whenwhere.places.AIRPORT_WORDS)   | "Airport", folded, in the languages a booking is likely written in.   |
|------------------------------------------------------------------|-----------------------------------------------------------------------|

### Functions

| [`airport_codes`](#whenwhere.places.airport_codes)(place, \*[, country])   | IATA codes of the scheduled airports serving `place` (any of its names), large ones first; only those in `country` (ISO 3166 alpha-2) when given.   |
|----------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------|
| [`airport_terms`](#whenwhere.places.airport_terms)(place, \*[, country])   | What may name `place`'s airport in free text: its IATA codes, then the airport words.                                                               |
| [`build_airports`](#whenwhere.places.build_airports)(csv_path, \*[, types]) | The rows of `data/airports.json` from OurAirports' `airports.csv`: `[iata, name, municipality, iso_country, type, other places it serves]`.         |
| [`fold`](#whenwhere.places.fold)(text)                            | Lower case, accents off, spacing collapsed: the one comparison every lookup here uses.                                                              |
| [`same_place`](#whenwhere.places.same_place)(name)                      | Every folded name of the place `name` names (itself at least).                                                                                      |

### whenwhere.places.AIRPORT_WORDS *: [frozenset](https://docs.python.org/3/builtins/stdtypes.html#frozenset)[[str](https://docs.python.org/3/builtins/stdtypes.html#str)]* *= frozenset({'aerodrom', 'aerodromio', 'aerodromo', 'aeroport', 'aeroporto', 'aeroportul', 'aeropuerto', 'airport', 'flughafen', 'flugplatz', 'flugvollur', 'flygplats', 'havaalani', 'havalimani', 'lentoasema', 'letisko', 'letiste', 'lotnisko', 'luchthaven', 'lufthavn', 'repuloter', 'zracna luka'})*

“Airport”, folded, in the languages a booking is likely written in.

### whenwhere.places.airport_codes(place, `*`, country=None)

IATA codes of the scheduled airports serving `place` (any of its names), large ones first;
only those in `country` (ISO 3166 alpha-2) when given.

```pycon
>>> airport_codes("Milan")
('BGY', 'LIN', 'MXP')
>>> airport_codes("Rome", country="IT")
('CIA', 'FCO')
```

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

### whenwhere.places.airport_terms(place, `*`, country=None)

What may name `place`’s airport in free text: its IATA codes, then the airport words.

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`...`](https://docs.python.org/3/builtins/constants.html#Ellipsis)]

### whenwhere.places.build_airports(csv_path, `*`, types=('large_airport', 'medium_airport'))

The rows of `data/airports.json` from OurAirports’ `airports.csv`:
`[iata, name, municipality, iso_country, type, other places it serves]`.

“Other places” are the keywords OurAirports gives that are not codes (Malpensa’s “Milano”).

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`list`](https://docs.python.org/3/builtins/stdtypes.html#list)]

### whenwhere.places.fold(text)

Lower case, accents off, spacing collapsed: the one comparison every lookup here uses.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### whenwhere.places.same_place(name)

Every folded name of the place `name` names (itself at least).

* **Return type:**
  [`frozenset`](https://docs.python.org/3/builtins/stdtypes.html#frozenset)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

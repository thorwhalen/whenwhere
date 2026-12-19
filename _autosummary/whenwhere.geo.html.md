# whenwhere.geo

Places and distances, and travel time by mode.

Geocoding is not here: a caller passes coordinates. A place is a `(lat, lon)` pair or a
mapping with `lat` and `lon` keys (and optionally `name` and `region`).

Travel time defaults to an *estimate*: great-circle distance times a detour factor, divided
by a speed, plus a fixed overhead (getting to the station, airport security). Each mode has an
**optimistic** speed (the fastest reasonable case: a lower bound on the time) and a
**typical** one. The feasibility checks flag a leg as violated only when even the optimistic
time does not fit, and warn when the typical time does not, so the estimate never invents an
impossibility that a real timetable would allow. Pass `router=` to use a real router
(OSRM, Valhalla, OpenRouteService, a timetable) instead.

### Module Attributes

| [`DFLT_MODES`](#whenwhere.geo.DFLT_MODES)   | Generic speed estimates per mode.                                                 |
|---------------------------------------------------------------|-----------------------------------------------------------------------------------|
| [`MODE_ALIASES`](#whenwhere.geo.MODE_ALIASES) | Other names people write for a mode.                                              |
| [`Router`](#whenwhere.geo.Router)       | A router answers `(a, b, mode) -> {"optimistic": min, "typical": min, "km": km}`. |

### Functions

| [`estimate_minutes`](#whenwhere.geo.estimate_minutes)(a, b, mode, \*[, modes])   | Optimistic and typical door-to-door minutes from `a` to `b` by `mode`.                  |
|----------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------|
| [`has_coordinates`](#whenwhere.geo.has_coordinates)(place)                      | True when [`latlon()`](#whenwhere.geo.latlon) can read the place. |
| [`haversine_km`](#whenwhere.geo.haversine_km)(a, b)                          | Great-circle distance in kilometres between two places.                                 |
| [`latlon`](#whenwhere.geo.latlon)(place)                               | `(lat, lon)` of a pair or a mapping with `lat`/`lon` keys.                              |
| [`mode_of`](#whenwhere.geo.mode_of)(name, \*[, modes])                  | The [`Mode`](#whenwhere.geo.Mode) for a name or alias.          |

### Classes

| [`Mode`](#whenwhere.geo.Mode)(optimistic_kmh, typical_kmh[, detour, ...])   | How fast a transport mode covers a great-circle distance (estimates, not timetables).   |
|-----------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------|

### whenwhere.geo.DFLT_MODES *: [dict](https://docs.python.org/3/builtins/stdtypes.html#dict)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [Mode](#whenwhere.geo.Mode)]* *= {'bike': Mode(optimistic_kmh=20, typical_kmh=15, detour=1.3, overhead_min=5, min_km=0.0), 'bus': Mode(optimistic_kmh=85, typical_kmh=55, detour=1.3, overhead_min=10, min_km=0.0), 'car': Mode(optimistic_kmh=100, typical_kmh=65, detour=1.3, overhead_min=10, min_km=0.0), 'ferry': Mode(optimistic_kmh=40, typical_kmh=25, detour=1.2, overhead_min=30, min_km=0.0), 'flight': Mode(optimistic_kmh=850, typical_kmh=700, detour=1.05, overhead_min=90, min_km=100), 'train': Mode(optimistic_kmh=250, typical_kmh=100, detour=1.2, overhead_min=20, min_km=0.0), 'walk': Mode(optimistic_kmh=5.5, typical_kmh=4.5, detour=1.3, overhead_min=0.0, min_km=0.0)}*

Generic speed estimates per mode. Replace or extend for a region or a client.

### whenwhere.geo.MODE_ALIASES *: [dict](https://docs.python.org/3/builtins/stdtypes.html#dict)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [str](https://docs.python.org/3/builtins/stdtypes.html#str)]* *= {'boat': 'ferry', 'coach': 'bus', 'cycle': 'bike', 'drive': 'car', 'fly': 'flight', 'high-speed train': 'train', 'on foot': 'walk', 'plane': 'flight', 'private car': 'car', 'rail': 'train', 'taxi': 'car', 'transfer': 'car'}*

Other names people write for a mode.

### *class* whenwhere.geo.Mode(optimistic_kmh, typical_kmh, detour=1.3, overhead_min=0.0, min_km=0.0)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

How fast a transport mode covers a great-circle distance (estimates, not timetables).

### whenwhere.geo.Router

A router answers `(a, b, mode) -> {"optimistic": min, "typical": min, "km": km}`.

alias of [`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[…], [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`float`](https://docs.python.org/3/builtins/functions.html#float)]]

### whenwhere.geo.estimate_minutes(a, b, mode, `*`, modes={'bike': Mode(optimistic_kmh=20, typical_kmh=15, detour=1.3, overhead_min=5, min_km=0.0), 'bus': Mode(optimistic_kmh=85, typical_kmh=55, detour=1.3, overhead_min=10, min_km=0.0), 'car': Mode(optimistic_kmh=100, typical_kmh=65, detour=1.3, overhead_min=10, min_km=0.0), 'ferry': Mode(optimistic_kmh=40, typical_kmh=25, detour=1.2, overhead_min=30, min_km=0.0), 'flight': Mode(optimistic_kmh=850, typical_kmh=700, detour=1.05, overhead_min=90, min_km=100), 'train': Mode(optimistic_kmh=250, typical_kmh=100, detour=1.2, overhead_min=20, min_km=0.0), 'walk': Mode(optimistic_kmh=5.5, typical_kmh=4.5, detour=1.3, overhead_min=0.0, min_km=0.0)})

Optimistic and typical door-to-door minutes from `a` to `b` by `mode`.

```pycon
>>> t = estimate_minutes((-33.45, -70.67), (-33.05, -71.62), "train")  # ~98 km
>>> round(t["optimistic"]), round(t["typical"]), round(t["km"])
(48, 91, 99)
```

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str), [`float`](https://docs.python.org/3/builtins/functions.html#float)]

### whenwhere.geo.has_coordinates(place)

True when [`latlon()`](#whenwhere.geo.latlon) can read the place.

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### whenwhere.geo.haversine_km(a, b)

Great-circle distance in kilometres between two places.

```pycon
>>> round(haversine_km((48.8566, 2.3522), (51.5074, -0.1278)))  # two capitals
344
>>> haversine_km((0, 0), (0, 0))
0.0
```

* **Return type:**
  [`float`](https://docs.python.org/3/builtins/functions.html#float)

### whenwhere.geo.latlon(place)

`(lat, lon)` of a pair or a mapping with `lat`/`lon` keys.

```pycon
>>> latlon((-33.45, -70.67)), latlon({"name": "x", "lat": -33.45, "lon": -70.67})
((-33.45, -70.67), (-33.45, -70.67))
```

* **Return type:**
  [`tuple`](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[`float`](https://docs.python.org/3/builtins/functions.html#float), [`float`](https://docs.python.org/3/builtins/functions.html#float)]

### whenwhere.geo.mode_of(name, `*`, modes={'bike': Mode(optimistic_kmh=20, typical_kmh=15, detour=1.3, overhead_min=5, min_km=0.0), 'bus': Mode(optimistic_kmh=85, typical_kmh=55, detour=1.3, overhead_min=10, min_km=0.0), 'car': Mode(optimistic_kmh=100, typical_kmh=65, detour=1.3, overhead_min=10, min_km=0.0), 'ferry': Mode(optimistic_kmh=40, typical_kmh=25, detour=1.2, overhead_min=30, min_km=0.0), 'flight': Mode(optimistic_kmh=850, typical_kmh=700, detour=1.05, overhead_min=90, min_km=100), 'train': Mode(optimistic_kmh=250, typical_kmh=100, detour=1.2, overhead_min=20, min_km=0.0), 'walk': Mode(optimistic_kmh=5.5, typical_kmh=4.5, detour=1.3, overhead_min=0.0, min_km=0.0)})

The [`Mode`](#whenwhere.geo.Mode) for a name or alias.

```pycon
>>> mode_of("Taxi") == DFLT_MODES["car"]
True
```

* **Return type:**
  [`Mode`](#whenwhere.geo.Mode)

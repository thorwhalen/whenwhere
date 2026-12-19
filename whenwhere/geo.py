# SPDX-License-Identifier: MIT
"""Places and distances, and travel time by mode.

Geocoding is not here: a caller passes coordinates. A place is a ``(lat, lon)`` pair or a
mapping with ``lat`` and ``lon`` keys (and optionally ``name`` and ``region``).

Travel time defaults to an *estimate*: great-circle distance times a detour factor, divided
by a speed, plus a fixed overhead (getting to the station, airport security). Each mode has an
**optimistic** speed (the fastest reasonable case: a lower bound on the time) and a
**typical** one. The feasibility checks flag a leg as violated only when even the optimistic
time does not fit, and warn when the typical time does not, so the estimate never invents an
impossibility that a real timetable would allow. Pass ``router=`` to use a real router
(OSRM, Valhalla, OpenRouteService, a timetable) instead.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass

EARTH_RADIUS_KM = 6371.0088  # mean Earth radius (IUGG)


def latlon(place) -> tuple[float, float]:
    """``(lat, lon)`` of a pair or a mapping with ``lat``/``lon`` keys.

    >>> latlon((-33.45, -70.67)), latlon({"name": "x", "lat": -33.45, "lon": -70.67})
    ((-33.45, -70.67), (-33.45, -70.67))
    """
    if isinstance(place, Mapping):
        lat, lon = place.get("lat"), place.get("lon", place.get("lng"))
    else:
        lat, lon = place
    if lat is None or lon is None:
        raise ValueError(f"place has no coordinates: {place!r}")
    lat, lon = float(lat), float(lon)
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError(f"coordinates out of range: {(lat, lon)}")
    return lat, lon


def has_coordinates(place) -> bool:
    """True when :func:`latlon` can read the place."""
    try:
        latlon(place)
        return True
    except (ValueError, TypeError, AttributeError):
        return False


def haversine_km(a, b) -> float:
    """Great-circle distance in kilometres between two places.

    >>> round(haversine_km((48.8566, 2.3522), (51.5074, -0.1278)))  # two capitals
    344
    >>> haversine_km((0, 0), (0, 0))
    0.0
    """
    (lat1, lon1), (lat2, lon2) = latlon(a), latlon(b)
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(h)))


# --------------------------------------------------------------------------- modes


@dataclass(frozen=True)
class Mode:
    """How fast a transport mode covers a great-circle distance (estimates, not timetables)."""

    optimistic_kmh: float
    typical_kmh: float
    detour: float = 1.3  # route length / great-circle length
    overhead_min: float = 0.0  # fixed time per leg: stations, airports, parking
    min_km: float = 0.0  # below this the mode is not used for real (no 5 km flights)


#: Generic speed estimates per mode. Replace or extend for a region or a client.
DFLT_MODES: dict[str, Mode] = {
    "walk": Mode(5.5, 4.5, 1.3),
    "bike": Mode(20, 15, 1.3, 5),
    "car": Mode(100, 65, 1.3, 10),
    "bus": Mode(85, 55, 1.3, 10),
    "train": Mode(250, 100, 1.2, 20),
    "ferry": Mode(40, 25, 1.2, 30),
    "flight": Mode(850, 700, 1.05, 90, min_km=100),
}
#: Other names people write for a mode.
MODE_ALIASES: dict[str, str] = {
    "drive": "car", "taxi": "car", "transfer": "car", "private car": "car",
    "coach": "bus", "rail": "train", "high-speed train": "train", "plane": "flight",
    "fly": "flight", "boat": "ferry", "on foot": "walk", "cycle": "bike",
}  # fmt: skip


def mode_of(name: str, *, modes: Mapping[str, Mode] = DFLT_MODES) -> Mode:
    """The :class:`Mode` for a name or alias.

    >>> mode_of("Taxi") == DFLT_MODES["car"]
    True
    """
    key = name.strip().lower()
    key = MODE_ALIASES.get(key, key)
    if key not in modes:
        raise KeyError(f"unknown mode {name!r}; known: {sorted(modes)}")
    return modes[key]


def estimate_minutes(
    a, b, mode: str, *, modes: Mapping[str, Mode] = DFLT_MODES
) -> dict[str, float]:
    """Optimistic and typical door-to-door minutes from ``a`` to ``b`` by ``mode``.

    >>> t = estimate_minutes((-33.45, -70.67), (-33.05, -71.62), "train")  # ~98 km
    >>> round(t["optimistic"]), round(t["typical"]), round(t["km"])
    (48, 91, 99)
    """
    m = mode_of(mode, modes=modes)
    km = haversine_km(a, b)
    route = km * m.detour
    return {
        "km": km,
        "optimistic": m.overhead_min + 60 * route / m.optimistic_kmh,
        "typical": m.overhead_min + 60 * route / m.typical_kmh,
    }


#: A router answers ``(a, b, mode) -> {"optimistic": min, "typical": min, "km": km}``.
Router = Callable[..., dict[str, float]]

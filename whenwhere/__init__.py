# SPDX-License-Identifier: MIT
"""Spatio-temporal sanity checks for itineraries.

Validation as constraint checking: given a trip (dates, timed items, places, transport
modes), say which constraints hold, which are violated, and which could not be checked, each
with its evidence and a margin. Pure Python standard library; every threshold is a keyword
argument and every data source (a router, an opening-hours parser, a holiday calendar) is a
seam with a working default.

>>> from whenwhere import validate, problems
>>> trip = {"start": "2028-10-06", "end": "2028-10-08", "items": [
...     {"id": "1", "date": "2028-10-07", "start": "02:00", "category": "museum"}]}
>>> [f.message for f in problems(validate(trip, ref="2026-12-19"))]
['02:00 is outside the usual 09:00-19:00 for a museum']
"""

from whenwhere.base import (
    ERROR,
    INFO,
    MET,
    UNKNOWN,
    VIOLATED,
    WARNING,
    Finding,
    problems,
)
from whenwhere.dates import (
    allen,
    as_date,
    day_span,
    plausible_date,
    resolve_year,
    within_trip,
)
from whenwhere.headings import day_heading, shift_date
from whenwhere.reading import date_order, numeric_readings, read_date, weekday_dates
from whenwhere.words import month_number, weekday_number
from whenwhere.completeness import DATE_SOURCES, complete_dates, completeness
from whenwhere.mentions import find_dates
from whenwhere.plan import (
    PLAN_CHECKS,
    check_dated,
    check_day_coverage,
    check_placed,
    check_source_dates,
    validate_plan,
)
from whenwhere.forms import heading_from_groups
from whenwhere.geo import (
    DFLT_MODES,
    Mode,
    estimate_minutes,
    haversine_km,
    latlon,
    mode_of,
)
from whenwhere.hours import (
    DFLT_WINDOWS,
    open_at,
    open_during,
    parse_opening_hours,
    plausible_time,
)
from whenwhere.itinerary import (
    DFLT_CHECKS,
    check_legs,
    check_opening_hours,
    check_order,
    check_place_vs_base,
    check_plausible_dates,
    check_times,
    check_within_trip,
    validate,
)

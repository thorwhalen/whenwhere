# SPDX-License-Identifier: MIT
"""The one record every check returns: a :class:`Finding`.

A check never answers with a bare ``bool``. It says what it checked, on what, whether the
constraint is ``met``, ``violated`` or ``unknown`` (could not tell: missing data, an
unparsable value), how bad a violation is, the evidence it used, and a ``margin``: how far
inside (positive) or outside (negative) the constraint the value sits, in the check's unit.
The margin is what lets a caller rank findings and tune thresholds instead of arguing with a
yes/no.

>>> f = Finding("within-trip", "item 3", VIOLATED, margin=-2, unit="days",
...             message="2 days after the trip ends")
>>> f.ok, f.to_dict()["outcome"]
(False, 'violated')
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

MET = "met"
VIOLATED = "violated"
UNKNOWN = "unknown"
OUTCOMES = (MET, VIOLATED, UNKNOWN)

ERROR = "error"
WARNING = "warning"
INFO = "info"
SEVERITIES = (ERROR, WARNING, INFO)


@dataclass(frozen=True)
class Finding:
    """The result of one check on one subject (an item, a day, a leg)."""

    check: str
    subject: str
    outcome: str
    severity: str = ERROR
    message: str = ""
    margin: float | None = None
    unit: str = ""
    evidence: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if self.outcome not in OUTCOMES:
            raise ValueError(f"outcome must be one of {OUTCOMES}, not {self.outcome!r}")
        if self.severity not in SEVERITIES:
            raise ValueError(
                f"severity must be one of {SEVERITIES}, not {self.severity!r}"
            )

    @property
    def ok(self) -> bool:
        """True unless the constraint is violated (``unknown`` is not a failure)."""
        return self.outcome != VIOLATED

    def to_dict(self) -> dict[str, Any]:
        """A JSON-ready dict."""
        return asdict(self)


def problems(findings, *, include_unknown: bool = False) -> list[Finding]:
    """The findings worth showing a person: violations, and optionally the unknowns.

    >>> fs = [Finding("a", "x", MET), Finding("b", "x", VIOLATED), Finding("c", "x", UNKNOWN)]
    >>> [f.check for f in problems(fs)], [f.check for f in problems(fs, include_unknown=True)]
    (['b'], ['b', 'c'])
    """
    keep = {VIOLATED, UNKNOWN} if include_unknown else {VIOLATED}
    return [f for f in findings if f.outcome in keep]

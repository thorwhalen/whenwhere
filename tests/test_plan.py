# SPDX-License-Identifier: MIT
"""Locale-aware reading, date mentions, provenance of inferred dates, plan-level checks.

Invented examples only.
"""

import json
import subprocess
import sys

from whenwhere import complete_dates, completeness, find_dates, read_date, validate_plan


def test_locale_breaks_only_a_tie():
    w = {"start": "2028-05-01", "end": "2028-07-31"}
    assert str(read_date("05/07", **w, locale="en-US")["date"]) == "2028-05-07"
    assert str(read_date("05/07", **w, locale="fr-FR")["date"]) == "2028-07-05"
    # the trip settles it whatever the locale says
    assert (
        str(
            read_date("05/07", start="2028-07-01", end="2028-07-10", locale="en-US")[
                "date"
            ]
        )
        == "2028-07-05"
    )
    assert read_date("05/07", **w, locale="en")["date"] is None


def test_mentions_confidence_is_the_callers_cost_choice():
    text = "Day trip, set off early; dinner 12 Sept."
    assert [m["text"] for m in find_dates(text)] == ["12 Sept."]
    assert find_dates("sun 3 and we go", min_confidence="high") == []


def test_inferred_dates_stay_flagged_until_confirmed():
    draft = [
        {"id": "a", "text": "Recital", "date": "2028-05-03"},
        {"id": "b", "text": "Picnic"},
    ]
    rec = {
        "anchor": "recital",
        "offset_days": 1,
        "reason": "the day after the recital",
        "evidence": "picnic the day after the recital",
    }
    lines, fs = complete_dates(draft, start="2028-05-01", infer=lambda line, dated: rec)
    assert lines[1]["date"] == "2028-05-04" and lines[1]["inferred"]["evidence"]
    assert completeness(fs) == 0.5
    lines[1]["date_confirmed"] = True
    _, fs = complete_dates(lines, start="2028-05-01")
    assert completeness(fs) == 1.0
    _, fs = complete_dates(
        [{"text": "x", "inferred": {"anchor": "nowhere"}}], start="2028-05-01"
    )
    assert fs[0].evidence["source"] == "proposed"


def test_plan_finds_missed_and_empty_days():
    it = {
        "start": "2028-05-01",
        "end": "2028-05-02",
        "items": [{"id": "1", "date": "2028-05-01", "category": "note"}],
    }
    fs = validate_plan(it, source="2 May: museum", ref="2026-12-19")
    bad = {(f.check, f.subject) for f in fs if f.outcome == "violated"}
    assert bad == {("day-coverage", "2028-05-02"), ("source-dates", "2 May")}


def test_cli_validate_source(tmp_path):
    p = tmp_path / "t.json"
    p.write_text(json.dumps({"start": "2028-05-01", "end": "2028-05-01", "items": []}))
    r = subprocess.run(
        [
            sys.executable,
            "-m",
            "whenwhere",
            "validate",
            str(p),
            "--json",
            "--source",
            "1 May lunch",
            "--ref",
            "2026-12-19",
        ],
        capture_output=True,
        text=True,
    )
    checks = {f["check"] for f in json.loads(r.stdout)}
    assert {"source-dates", "day-coverage"} <= checks

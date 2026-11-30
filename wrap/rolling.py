"""Weekly close-outs: one newly ended synthetic campaign per week.

A real ops team closes out campaigns as they end. This module mimics that:
each run adds one campaign whose flight ended last Sunday, runs it through
the same pipeline, and writes its PDF wrap report. Finished close-outs are
never changed; only the newest `keep` are kept so the repo stays small.

Like everything else here, the data is synthetic. The random seed comes from
the ISO week, so re-running a week gives exactly the same files.

    data/closeouts/<id>/*.csv          inputs, same layout as data/
    docs/closeouts/<id>_wrap_report.pdf
"""

from __future__ import annotations

import csv
import random
import shutil
from datetime import date, timedelta
from pathlib import Path

from wrap import generate, pipeline

KEEP = 12

# Fictional advertisers for the weekly close-outs. Any likeness to a real
# brand is accidental.
ADVERTISERS = [
    "Altona Optics", "Speicher Tea", "Fleet Fitness", "Kai Audio",
    "Wattwurm Travel", "Deichgraf Insurance", "Moewe Mobile", "Pier Pet Food",
    "Hanse Hotels", "Lotsen Learning", "Kranich Air", "Elbsand Skincare",
]

# One of these (or none) is planted per week. The unmapped-ID case stays in
# the fixed sample only, so the "Unknown IDs" list keeps one known entry.
ISSUES = ["large_gap", "review_gap", "date_shift", "underdelivery", "high_ivt", None]


def last_sunday(today: date) -> date:
    """The most recent Sunday on or before `today`."""
    return today - timedelta(days=(today.weekday() + 1) % 7)


def campaign_id(week_end: date) -> str:
    year, week, _ = week_end.isocalendar()
    return f"W{year}-{week:02d}"


def build_week(week_end: date) -> dict[str, list[dict]]:
    """Build the input tables for the campaign that ended on `week_end`."""
    year, week, _ = week_end.isocalendar()
    rng = random.Random(year * 100 + week)
    cid = campaign_id(week_end)
    advertiser = ADVERTISERS[(year * 53 + week) % len(ADVERTISERS)]

    length = rng.randint(14, 28)
    start = week_end - timedelta(days=length - 1)
    lines = [
        {"campaign_id": cid, "advertiser": advertiser, "line_id": f"{cid}-L{n + 1}",
         "format": rng.choice(list(generate.FORMATS)), "start": start, "end": week_end}
        for n in range(5)
    ]

    issue = rng.choice(ISSUES)
    if issue == "date_shift":
        hit = [l["line_id"] for l in lines]
    elif issue:
        hit = [rng.choice(lines)["line_id"]]
    else:
        hit = []

    tables: dict[str, list[dict]] = {name: [] for name in pipeline.INPUT_TABLES}
    for n, l in enumerate(lines):
        line_issue = issue if l["line_id"] in hit else None
        generate._emit_line(rng, l, 1000 + week * 5 + n, line_issue, tables)
    tables["planted_issues"] = [{"issue": issue, "campaign_id": cid, "line_id": lid} for lid in hit]
    return tables


def write_week(week_end: date, data_dir: Path) -> Path:
    out = data_dir / campaign_id(week_end)
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in build_week(week_end).items():
        fields = list(rows[0]) if rows else ["issue", "campaign_id", "line_id"]
        with (out / f"{name}.csv").open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
    return out


def closeout_dirs(data_dir: Path = pipeline.ROOT / "data" / "closeouts") -> list[Path]:
    """Close-out input folders, newest first."""
    if not data_dir.exists():
        return []
    return sorted((p for p in data_dir.iterdir() if p.is_dir()), reverse=True)


def prune(data_dir: Path, docs_dir: Path, keep: int = KEEP) -> list[str]:
    """Remove all but the newest `keep` close-outs. Returns the removed IDs."""
    removed = []
    for old in closeout_dirs(data_dir)[keep:]:
        shutil.rmtree(old)
        (docs_dir / f"{old.name}_wrap_report.pdf").unlink(missing_ok=True)
        removed.append(old.name)
    return removed


def add_week(today: date, root: Path = pipeline.ROOT, keep: int = KEEP) -> tuple[str, bool]:
    """Add the close-out for the week that ended last Sunday.

    Returns (campaign_id, created). Running twice in a week does nothing new.
    """
    from wrap import report  # PDF libraries only needed here

    week_end = last_sunday(today)
    cid = campaign_id(week_end)
    data_dir, docs_dir = root / "data" / "closeouts", root / "docs" / "closeouts"
    if (data_dir / cid).exists():
        return cid, False

    config = pipeline.load_config()
    con = pipeline.run(input_dir=write_week(week_end, data_dir), config=config)
    build_dir = root / "reports" / "closeouts"
    build_dir.mkdir(parents=True, exist_ok=True)
    pdf = report.build_pdf(con, cid, build_dir, config)
    docs_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy(pdf, docs_dir / pdf.name)
    prune(data_dir, docs_dir, keep)
    return cid, True

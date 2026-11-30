"""Tests: the pipeline must find every planted problem, and nothing else.

The generator writes an answer key (planted_issues.csv). These tests run the
pipeline on freshly generated data and compare its flags with that key.
"""

from __future__ import annotations

import copy
import csv
from pathlib import Path

import pytest

from wrap import generate, pipeline

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def data_dir(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("data")
    generate.write(out)
    return out


@pytest.fixture(scope="module")
def con(data_dir):
    return pipeline.run(input_dir=data_dir)


@pytest.fixture(scope="module")
def planted(data_dir) -> dict[str, set[str]]:
    key: dict[str, set[str]] = {}
    with (data_dir / "planted_issues.csv").open() as f:
        for row in csv.DictReader(f):
            key.setdefault(row["issue"], set()).add(row["line_id"])
    return key


def lines_where(con, condition: str) -> set[str]:
    return {r[0] for r in con.execute(f"SELECT line_id FROM line_kpis WHERE {condition}").fetchall()}


# --- generator ---------------------------------------------------------------

def test_generator_is_repeatable():
    assert generate.build(seed=7) == generate.build(seed=7)


def test_committed_sample_data_matches_generator(data_dir):
    """data/ in the repo should be exactly what `python -m wrap generate` writes."""
    for name in pipeline.INPUT_TABLES + ["planted_issues"]:
        assert (ROOT / "data" / f"{name}.csv").read_text() == (data_dir / f"{name}.csv").read_text(), name


def test_every_issue_type_is_planted(planted):
    assert set(planted) == set(generate.ISSUE_TYPES)


# --- reconciliation ------------------------------------------------------------

def test_large_gaps_are_exactly_the_planted_ones(con, planted):
    # Over 10%: the planted large gap, plus the unmapped line (DSP shows 0 -> -100%).
    assert lines_where(con, "abs(gap_pct) > 10") == planted["large_gap"] | planted["unmapped_id"]


def test_review_band_gap_is_found(con, planted):
    assert lines_where(con, "abs(gap_pct) BETWEEN 5 AND 10") == planted["review_gap"]


def test_unmapped_dsp_id_goes_to_exceptions(con, planted):
    (line,) = planted["unmapped_id"]
    assert lines_where(con, "missing_in_dsp") == {line}
    rows = con.execute("SELECT source, rows FROM map_exceptions").fetchall()
    assert len(rows) == 1 and rows[0][0] == "dsp" and rows[0][1] > 0


def test_date_shift_is_detected(con, planted):
    assert lines_where(con, "date_shift_suspected") == planted["date_shift"]
    tz = lines_where(con, "dsp_report_timezone = 'America/New_York'")
    assert tz == planted["date_shift"]


def test_date_shift_does_not_change_totals(con, planted):
    # A shifted report still adds up; only the days are off.
    assert lines_where(con, "date_shift_suspected AND abs(gap_pct) > 5") == set()


def test_underdelivery_is_flagged(con, planted):
    assert lines_where(con, "underdelivered") == planted["underdelivery"]


def test_high_ivt_is_flagged(con, planted):
    assert lines_where(con, "high_ivt") == planted["high_ivt"]


# --- KPIs and billing ----------------------------------------------------------

def test_no_impressions_lost_on_the_way(con, data_dir):
    with (data_dir / "ad_server.csv").open() as f:
        raw_total = sum(int(r["impressions"]) for r in csv.DictReader(f))
    (pipeline_total,) = con.execute("SELECT sum(delivered_impressions) FROM line_kpis").fetchone()
    assert pipeline_total == raw_total


def test_billable_never_exceeds_booked(con):
    (over,) = con.execute("SELECT count(*) FROM line_kpis WHERE billable_impressions > booked_impressions").fetchone()
    assert over == 0


def test_thresholds_come_from_config(data_dir):
    config = copy.deepcopy(pipeline.load_config())
    config["thresholds"]["underdelivery_pct"] = 101.0
    strict = pipeline.run(input_dir=data_dir, config=config)
    (n,) = strict.execute("SELECT count(*) FROM line_kpis WHERE underdelivered").fetchone()
    assert n > 1


# --- Harsh's exercise ------------------------------------------------------------

@pytest.mark.xfail(reason="Exercise: write sql/04_label_gaps.sql, then delete this line", strict=False)
def test_gap_labels(con, planted):
    labels = dict(con.execute("SELECT line_id, gap_label FROM recon_labels").fetchall())
    assert set(labels.values()) <= {"OK", "Review", "Investigate"}
    investigate = {k for k, v in labels.items() if v == "Investigate"}
    review = {k for k, v in labels.items() if v == "Review"}
    assert investigate == planted["large_gap"] | planted["unmapped_id"]
    assert review == planted["review_gap"]
    assert all(v == "OK" for k, v in labels.items() if k not in investigate | review)

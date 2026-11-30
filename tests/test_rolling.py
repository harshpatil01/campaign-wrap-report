"""Weekly close-outs: each week's planted problem is found, and nothing else."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from wrap import pipeline, rolling

FLAGS = {
    "large_gap": "abs(gap_pct) > 10",
    "review_gap": "abs(gap_pct) BETWEEN 5 AND 10",
    "date_shift": "date_shift_suspected",
    "underdelivery": "underdelivered",
    "high_ivt": "high_ivt",
}

# 26 consecutive weeks, so every issue type (and some clean weeks) come up.
WEEKS = [date(2026, 11, 29) - timedelta(weeks=n) for n in range(26)]


def test_last_sunday():
    assert rolling.last_sunday(date(2026, 11, 30)) == date(2026, 11, 29)  # Monday
    assert rolling.last_sunday(date(2026, 11, 29)) == date(2026, 11, 29)  # Sunday
    assert rolling.campaign_id(date(2026, 11, 29)) == "W2026-48"


def test_weeks_are_repeatable():
    assert rolling.build_week(WEEKS[0]) == rolling.build_week(WEEKS[0])
    assert rolling.build_week(WEEKS[0]) != rolling.build_week(WEEKS[1])


def test_weeks_cover_every_issue():
    seen = {r["issue"] for w in WEEKS for r in rolling.build_week(w)["planted_issues"]}
    assert seen == {i for i in rolling.ISSUES if i}


@pytest.mark.parametrize("week_end", WEEKS, ids=rolling.campaign_id)
def test_weekly_closeout_flags_match_planted(tmp_path, week_end):
    folder = rolling.write_week(week_end, tmp_path)
    con = pipeline.run(input_dir=folder)
    planted = rolling.build_week(week_end)["planted_issues"]
    for issue, condition in FLAGS.items():
        expected = {r["line_id"] for r in planted if r["issue"] == issue}
        found = {r[0] for r in con.execute(f"SELECT line_id FROM line_kpis WHERE {condition}").fetchall()}
        assert found == expected, issue
    assert con.execute("SELECT count(*) FROM map_exceptions").fetchone() == (0,)
    (end,) = con.execute("SELECT max(end_date) FROM stg_plan").fetchone()
    assert end == week_end


def test_prune_keeps_newest(tmp_path):
    data, docs = tmp_path / "data", tmp_path / "docs"
    docs.mkdir()
    for w in WEEKS[:5]:
        rolling.write_week(w, data)
        (docs / f"{rolling.campaign_id(w)}_wrap_report.pdf").write_text("x")
    removed = rolling.prune(data, docs, keep=3)
    assert sorted(removed) == sorted(rolling.campaign_id(w) for w in WEEKS[3:5])
    assert [p.name for p in rolling.closeout_dirs(data)] == [rolling.campaign_id(w) for w in WEEKS[:3]]
    assert len(list(docs.iterdir())) == 3

"""Tests for the outputs: action list, PDF and Excel log."""

from __future__ import annotations

from openpyxl import load_workbook

from wrap import narrative, pipeline, report


def test_action_list_covers_planted_problems(con, planted):
    flagged: dict[str, set[str]] = {}
    for (cid,) in con.execute("SELECT campaign_id FROM campaign_kpis").fetchall():
        lines = report.rows(con, "FROM line_kpis WHERE campaign_id = ?", [cid])
        for a in narrative.actions(lines):
            flagged.setdefault(a["flag"], set()).add(a["line_id"])
    assert flagged["Under-delivery"] == planted["underdelivery"]
    assert flagged["High invalid traffic"] == planted["high_ivt"]
    assert flagged["Missing in DSP"] == planted["unmapped_id"]
    # Date shift is listed once per campaign, under its first line.
    assert flagged["Date shift"] == {min(planted["date_shift"])}


def test_pdfs_and_excel_are_built(con, tmp_path):
    paths = report.build_all(con, pipeline.load_config(), tmp_path)
    pdfs = [p for p in paths if p.suffix == ".pdf"]
    assert len(pdfs) == 6
    assert all(p.read_bytes()[:4] == b"%PDF" for p in pdfs)

    wb = load_workbook(tmp_path / "discrepancy_log.xlsx")
    assert wb.sheetnames == ["Flags", "All lines", "Unknown IDs"]
    assert wb["All lines"].max_row == 31  # header + 30 line items
    assert wb["Flags"].max_row > 1


def test_json_export_has_every_campaign_and_line(con):
    from wrap import export

    data = export.build(con, pipeline.load_config())
    sample = [c for c in data["campaigns"] if not c["closeout"]]
    assert len(sample) == 6
    assert sum(len(c["lines"]) for c in sample) == 30
    assert all(c["daily"] and c["summary"] for c in data["campaigns"])
    lines = [line for c in data["campaigns"] for line in c["lines"]]
    assert all(line["daily"] for line in lines)
    # Per-line daily ad server totals add up to the line total.
    assert all(sum(d["ad_server"] for d in line["daily"]) == line["delivered_impressions"] for line in lines)

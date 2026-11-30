"""Export the pipeline results as one JSON file for the web dashboard.

The Lovable dashboard reads this file; it never recalculates anything.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from wrap import narrative, pipeline, rolling
from wrap.report import rows


def _clean(value):
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, float):
        return round(value, 3)
    return value


def _clean_rows(items: list[dict]) -> list[dict]:
    return [{k: _clean(v) for k, v in r.items()} for r in items]


def _campaigns(con, pdf_dir: str, closeout: bool) -> list[dict]:
    campaigns = []
    for c in rows(con, "FROM campaign_kpis"):
        cid = c["campaign_id"]
        lines = rows(con, """
            SELECT k.*, s.same_day_error_pct, s.shifted_day_error_pct
            FROM line_kpis k LEFT JOIN recon_date_shift s USING (line_id)
            WHERE k.campaign_id = ? ORDER BY k.line_id""", [cid])
        for line in lines:
            # Per-line daily series for the dashboard's drill-down panel.
            line["daily"] = [
                {"date": d.isoformat(), "ad_server": a, "dsp": x}
                for d, a, x in con.execute("""
                    SELECT date, ad_server_impressions, dsp_impressions
                    FROM recon_daily WHERE line_id = ? ORDER BY date""", [line["line_id"]]).fetchall()
            ]
        daily = rows(con, """
            SELECT r.date, sum(r.ad_server_impressions) AS ad_server, sum(r.dsp_impressions) AS dsp
            FROM recon_daily r JOIN stg_plan p USING (line_id)
            WHERE p.campaign_id = ? GROUP BY r.date ORDER BY r.date""", [cid])
        campaigns.append({
            **{k: _clean(v) for k, v in c.items()},
            "closeout": closeout,
            "summary": narrative.summary(c, lines),
            "actions": narrative.actions(lines),
            "lines": _clean_rows(lines),
            "daily": _clean_rows(daily),
            "pdf": f"{pdf_dir}/{cid}_wrap_report.pdf",
        })
    return campaigns


def build(con, config: dict) -> dict:
    """The fixed sample campaigns, then the weekly close-outs (newest first)."""
    campaigns = _campaigns(con, "docs/sample", closeout=False)
    for folder in rolling.closeout_dirs():
        weekly = pipeline.run(input_dir=folder, config=config)
        campaigns += _campaigns(weekly, "docs/closeouts", closeout=True)
    return {
        "note": "Synthetic data for a portfolio project. No real campaigns, advertisers or clients. "
                "Campaigns marked closeout are added weekly by an automated job.",
        "thresholds": config["thresholds"],
        "campaigns": campaigns,
        "unknown_ids": _clean_rows(rows(con, "FROM map_exceptions")),
    }


def write(con, config: dict, path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(build(con, config), indent=1), encoding="utf-8")
    return path

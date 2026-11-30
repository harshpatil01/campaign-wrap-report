"""Build the outputs: one PDF wrap report per campaign + one Excel log.

The numbers all come from the pipeline's tables (line_kpis, campaign_kpis,
recon_daily, map_exceptions). This file only lays them out.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from types import SimpleNamespace

from jinja2 import Environment, FileSystemLoader
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from weasyprint import HTML

from wrap import charts, narrative

TEMPLATES = Path(__file__).resolve().parent / "templates"


def rows(con, sql: str, params: list | None = None) -> list[dict]:
    """Run a query and return a list of dicts (column name -> value)."""
    cur = con.execute(sql, params or [])
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def _weighted(lines: list[dict], value: str, weight: str = "delivered_impressions") -> float:
    total = sum(l[weight] for l in lines)
    return sum((l[value] or 0) * l[weight] for l in lines) / total if total else 0.0


def build_pdf(con, campaign_id: str, out_dir: Path, config: dict) -> Path:
    (c,) = rows(con, "FROM campaign_kpis WHERE campaign_id = ?", [campaign_id])
    lines = rows(con, "FROM line_kpis WHERE campaign_id = ? ORDER BY line_id", [campaign_id])
    daily = con.execute(
        """SELECT r.date, sum(r.ad_server_impressions), sum(r.dsp_impressions)
           FROM recon_daily r JOIN stg_plan p USING (line_id)
           WHERE p.campaign_id = ? GROUP BY r.date ORDER BY r.date""",
        [campaign_id],
    ).fetchall()
    exceptions = rows(con, "FROM map_exceptions") if any(l["missing_in_dsp"] for l in lines) else []

    t = config["thresholds"]
    chart_dir = out_dir / "charts"
    chart_dir.mkdir(parents=True, exist_ok=True)
    daily_png = charts.daily_delivery(daily, chart_dir / f"{campaign_id}_daily.png")
    gap_png = charts.line_gaps(
        [(f"{l['line_id']} {l['format']}", None if l["missing_in_dsp"] else l["gap_pct"]) for l in lines],
        t["review_pct"], t["investigate_pct"], chart_dir / f"{campaign_id}_gaps.png",
    )

    env = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=True)
    html = env.get_template("wrap_report.html.j2").render(
        c=SimpleNamespace(**c),
        lines=[SimpleNamespace(**l) for l in lines],
        summary=narrative.summary(c, lines),
        actions=[SimpleNamespace(**a) for a in narrative.actions(lines)],
        exceptions=[SimpleNamespace(**e) for e in exceptions],
        ctr_target=_weighted(lines, "ctr_target_pct"),
        viewability=_weighted(lines, "viewability_pct"),
        view_target=lines[0]["viewability_target_pct"],
        review_pct=t["review_pct"],
        investigate_pct=t["investigate_pct"],
        daily_chart=daily_png.resolve().as_uri(),
        gap_chart=gap_png.resolve().as_uri(),
        generated=date.today().strftime("%d %b %Y"),
    )
    pdf_path = out_dir / f"{campaign_id}_wrap_report.pdf"
    HTML(string=html, base_url=str(out_dir)).write_pdf(pdf_path)
    return pdf_path


def build_excel(con, out_dir: Path) -> Path:
    """Discrepancy log for the ops team: flags, all lines, unknown IDs."""
    wb = Workbook()
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill("solid", fgColor="1F3A5F")

    def sheet(ws, data: list[dict]):
        if not data:
            ws.append(["Nothing to show"])
            return
        cols = list(data[0])
        ws.append(cols)
        for r in data:
            ws.append([r[c] for c in cols])
        for cell in ws[1]:
            cell.font, cell.fill = header_font, header_fill
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        for i, col in enumerate(cols, start=1):
            width = max(len(str(col)), *(len(str(r[col])) for r in data)) + 2
            ws.column_dimensions[get_column_letter(i)].width = min(width, 70)

    flags = []
    for c in rows(con, "SELECT campaign_id, advertiser FROM campaign_kpis"):
        lines = rows(con, "FROM line_kpis WHERE campaign_id = ?", [c["campaign_id"]])
        for a in narrative.actions(lines):
            flags.append({"campaign_id": c["campaign_id"], "advertiser": c["advertiser"],
                          "priority": f"P{a['priority']}", "flag": a["flag"],
                          "detail": a["detail"], "next_step": a["action"]})

    ws = wb.active
    ws.title = "Flags"
    sheet(ws, flags)
    sheet(wb.create_sheet("All lines"), rows(con, "FROM line_kpis"))
    sheet(wb.create_sheet("Unknown IDs"), rows(con, "FROM map_exceptions"))

    path = out_dir / "discrepancy_log.xlsx"
    wb.save(path)
    return path


def build_all(con, config: dict, out_dir: str | Path) -> list[Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = [build_pdf(con, cid, out, config)
             for (cid,) in con.execute("SELECT campaign_id FROM campaign_kpis").fetchall()]
    paths.append(build_excel(con, out))
    return paths

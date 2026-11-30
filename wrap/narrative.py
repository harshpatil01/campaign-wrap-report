"""Write the report's summary and action list from the numbers.

Plain rules and sentence templates, no AI: every sentence comes straight from
a number in the pipeline, so nothing can be made up.
"""

from __future__ import annotations


def _n(x: float) -> str:
    return f"{x:,.0f}"


def _eur(x: float) -> str:
    return f"€{x:,.0f}"


def summary(campaign: dict, lines: list[dict]) -> list[str]:
    """A few short sentences for page 1."""
    c = campaign
    out = [
        f"The campaign delivered {_n(c['delivered_impressions'])} of {_n(c['booked_impressions'])} "
        f"booked impressions ({c['delivery_pct']:.1f}%) across {c['line_items']} line items, "
        f"with a CTR of {c['ctr_pct']:.2f}%."
    ]

    met = [l for l in lines if l["viewability_pct"] is not None
           and l["viewability_pct"] >= l["viewability_target_pct"]]
    out.append(
        f"{len(met)} of {len(lines)} line items met the "
        f"{lines[0]['viewability_target_pct']:.0f}% viewability target."
    )

    out.append(
        f"Media spend in the DSP was {_eur(c['dsp_spend_eur'])} against a budget of "
        f"{_eur(c['budget_eur'])}. Billable value, based on ad server counts capped at "
        f"booked volume, is {_eur(c['billable_eur'])}."
    )

    issues = len(actions(lines))
    out.append(
        "No delivery or data issues need follow-up." if issues == 0
        else f"{issues} item{'s' if issues > 1 else ''} need{'' if issues > 1 else 's'} "
             "follow-up before invoicing (see the action list)."
    )
    return out


def actions(lines: list[dict]) -> list[dict]:
    """One entry per thing an ops person should do, most urgent first."""
    items = []
    for l in lines:
        who = f"{l['line_id']} ({l['format']})"
        if l["missing_in_dsp"]:
            items.append({
                "priority": 1, "line_id": l["line_id"], "flag": "Missing in DSP",
                "detail": f"{who}: no DSP rows matched this line. The DSP ID in the "
                          "trafficking sheet is probably wrong (see unknown IDs).",
                "action": "Fix the ID mapping and re-run.",
            })
        elif l["gap_label"] == "Investigate":
            items.append({
                "priority": 1, "line_id": l["line_id"], "flag": "Discrepancy: investigate",
                "detail": f"{who}: DSP counted {l['gap_pct']:+.1f}% vs the ad server.",
                "action": "Raise with the DSP / vendor before billing.",
            })
        elif l["gap_label"] == "Review":
            items.append({
                "priority": 2, "line_id": l["line_id"], "flag": "Discrepancy: review",
                "detail": f"{who}: DSP counted {l['gap_pct']:+.1f}% vs the ad server.",
                "action": "Check tags and setup; note it in the client report.",
            })
        if l["underdelivered"]:
            items.append({
                "priority": 1, "line_id": l["line_id"], "flag": "Under-delivery",
                "detail": f"{who}: ended at {l['delivery_pct']:.1f}% of booked impressions.",
                "action": "Agree a make-good or credit with the client team.",
            })
        if l["high_ivt"]:
            items.append({
                "priority": 1, "line_id": l["line_id"], "flag": "High invalid traffic",
                "detail": f"{who}: {l['ivt_pct']:.1f}% invalid traffic measured.",
                "action": "Review inventory sources; consider excluding IVT from billing.",
            })
    # A date shift usually hits a whole report, so list it once.
    shifted = [l for l in lines if l["date_shift_suspected"]]
    if shifted:
        ids = ", ".join(l["line_id"] for l in shifted)
        items.append({
            "priority": 3, "line_id": shifted[0]["line_id"], "flag": "Date shift",
            "detail": f"{ids}: DSP days run one day early (report timezone "
                      f"{shifted[0]['dsp_report_timezone']}). Totals still match.",
            "action": "Re-pull the DSP report in the ad server's timezone.",
        })
    return sorted(items, key=lambda i: (i["priority"], i["line_id"]))

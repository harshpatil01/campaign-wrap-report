"""Generate synthetic campaign exports with known, planted problems.

Everything here is made up: advertisers, IDs and numbers. The random seed is
fixed, so the same files come out every time. The planted problems are
written to `planted_issues.csv`, which works as an answer key: the tests
check that the pipeline finds every one of them and nothing else.

Files written to the output folder:
    campaign_plan.csv    booking / insertion order, one row per line item
    id_mapping.csv       trafficking sheet: line item -> ad server + DSP IDs
    ad_server.csv        daily delivery from the first-party ad server
    dsp.csv              daily delivery and spend from the buying platform
    verification.csv     daily measured, viewable and invalid impressions
    planted_issues.csv   the answer key
"""

from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from pathlib import Path

SEED = 42

# Fictional advertisers. Any likeness to a real brand is accidental.
ADVERTISERS = [
    "Nordlicht Coffee",
    "Elbe Mobility",
    "Hafenblick Bank",
    "Kiesel Outdoor",
    "Lumen Streaming",
    "Brise Home",
]

FORMATS = {
    # format: (CPM in EUR, typical CTR, viewability range)
    "Display": (6.0, 0.0010, (0.55, 0.72)),
    "Native": (9.0, 0.0025, (0.60, 0.76)),
    "Video": (18.0, 0.0060, (0.70, 0.85)),
}

# Weekday shape of daily delivery, Monday first. It makes daily volumes
# uneven, which is what lets the date-shift check work.
WEEKDAY_FACTOR = [1.05, 1.10, 1.10, 1.05, 1.00, 0.80, 0.80]

ISSUE_TYPES = [
    "large_gap",      # DSP counts >10% more than the ad server
    "review_gap",     # DSP counts 5-10% more than the ad server
    "date_shift",     # DSP export for one campaign is a day early (timezone)
    "unmapped_id",    # trafficking sheet has a typo in one DSP ID
    "underdelivery",  # line ended well under its booked volume
    "high_ivt",       # verification vendor saw high invalid traffic
]


def _daily_volumes(rng: random.Random, total: int, days: list[date]) -> list[int]:
    """Split a total over the flight days with a weekday shape and noise."""
    weights = [WEEKDAY_FACTOR[d.weekday()] * rng.uniform(0.85, 1.15) for d in days]
    scale = total / sum(weights)
    return [round(w * scale) for w in weights]


def _emit_line(rng: random.Random, l: dict, i: int, issue: str | None, tables: dict[str, list[dict]]) -> None:
    """Write one line item's plan, mapping and daily rows into `tables`.

    Shared by the fixed sample (`build`) and the weekly close-outs
    (`wrap.rolling`). The order of random draws matters: changing it changes
    the committed sample data.
    """
    plan, mapping = tables["campaign_plan"], tables["id_mapping"]
    ad_server, dsp, verification = tables["ad_server"], tables["dsp"], tables["verification"]
    cpm, ctr, (v_lo, v_hi) = FORMATS[l["format"]]
    days = [l["start"] + timedelta(days=n) for n in range((l["end"] - l["start"]).days + 1)]

    booked = rng.randint(4, 30) * 50_000
    placement_id = f"AS-{10001 + i}"
    dsp_line_id = f"DSP-{50001 + i * 7}"

    plan.append(
        {
            "campaign_id": l["campaign_id"],
            "advertiser": l["advertiser"],
            "line_id": l["line_id"],
            "format": l["format"],
            "start_date": l["start"].isoformat(),
            "end_date": l["end"].isoformat(),
            "booked_impressions": booked,
            "cpm_eur": cpm,
            "budget_eur": round(booked * cpm / 1000, 2),
            "ctr_target_pct": round(ctr * 100, 2),
            "viewability_target_pct": 70.0,
        }
    )

    # Trafficking sheet. For the unmapped line, two digits are swapped.
    mapped_dsp_id = dsp_line_id
    if issue == "unmapped_id":
        digits = dsp_line_id[4:]
        mapped_dsp_id = "DSP-" + digits[:-2] + digits[-1] + digits[-2]
        if mapped_dsp_id == dsp_line_id:  # e.g. ...55; force a real typo
            mapped_dsp_id = "DSP-" + digits[:-1] + str((int(digits[-1]) + 1) % 10)
    mapping.append(
        {"line_id": l["line_id"], "ad_server_placement_id": placement_id, "dsp_line_id": mapped_dsp_id}
    )

    # Delivery: normally 98-103% of booked, one line clearly under.
    delivery_ratio = rng.uniform(0.80, 0.86) if issue == "underdelivery" else rng.uniform(0.98, 1.03)
    imps = _daily_volumes(rng, round(booked * delivery_ratio), days)

    # Gap between DSP and ad server. DSPs usually count a little more.
    if issue == "large_gap":
        gap = rng.uniform(0.13, 0.16)
    elif issue == "review_gap":
        gap = rng.uniform(0.065, 0.085)
    else:
        gap = rng.uniform(0.02, 0.04)

    viewability = rng.uniform(v_lo, v_hi)
    ivt_rate = rng.uniform(0.05, 0.07) if issue == "high_ivt" else rng.uniform(0.003, 0.015)
    tz = "America/New_York" if issue == "date_shift" else "Europe/Berlin"

    for d, n in zip(days, imps):
        clicks = round(n * ctr * rng.uniform(0.8, 1.2))
        ad_server.append(
            {"date": d.isoformat(), "placement_id": placement_id, "impressions": n, "clicks": clicks}
        )

        day_gap = gap + rng.uniform(-0.008, 0.008)
        dsp_imps = round(n * (1 + day_gap))
        # Simplified timezone problem: the whole export lands one day early.
        dsp_date = d - timedelta(days=1) if issue == "date_shift" else d
        dsp.append(
            {
                "report_date": dsp_date.isoformat(),
                "dsp_line_id": dsp_line_id,
                "report_timezone": tz,
                "impressions": dsp_imps,
                "clicks": round(clicks * (1 + day_gap)),
                "spend_eur": round(dsp_imps * cpm / 1000, 2),
            }
        )

        measured = round(n * rng.uniform(0.96, 0.99))
        verification.append(
            {
                "date": d.isoformat(),
                "placement_id": placement_id,
                "measured_impressions": measured,
                "viewable_impressions": round(measured * viewability * rng.uniform(0.97, 1.03)),
                "ivt_impressions": round(measured * ivt_rate),
            }
        )


def build(seed: int = SEED) -> dict[str, list[dict]]:
    """Build all tables in memory and return them as lists of row dicts."""
    rng = random.Random(seed)

    plan, mapping, ad_server, dsp, verification = [], [], [], [], []

    # 6 campaigns x 5 lines = 30 line items, all ended before 30 Nov 2026.
    lines = []
    line_no = 0
    for c_idx, advertiser in enumerate(ADVERTISERS):
        campaign_id = f"C{c_idx + 1:03d}"
        start = date(2026, 10, 1) + timedelta(days=rng.randint(0, 20))
        length = rng.randint(14, 28)
        end = start + timedelta(days=length - 1)
        for _ in range(5):
            line_no += 1
            fmt = rng.choice(list(FORMATS))
            lines.append(
                {
                    "campaign_id": campaign_id,
                    "advertiser": advertiser,
                    "line_id": f"L{line_no:03d}",
                    "format": fmt,
                    "start": start,
                    "end": end,
                }
            )

    # Pick which lines get which planted problem. Each problem sits in a
    # different campaign so they don't mask each other.
    campaigns = sorted({l["campaign_id"] for l in lines})
    rng.shuffle(campaigns)
    issue_campaign = dict(zip(ISSUE_TYPES, campaigns))
    planted = []
    issue_by_line: dict[str, str] = {}
    for issue, cid in issue_campaign.items():
        if issue == "date_shift":
            # Affects every line in the campaign.
            for l in lines:
                if l["campaign_id"] == cid:
                    issue_by_line[l["line_id"]] = issue
                    planted.append({"issue": issue, "campaign_id": cid, "line_id": l["line_id"]})
        else:
            l = rng.choice([l for l in lines if l["campaign_id"] == cid])
            issue_by_line[l["line_id"]] = issue
            planted.append({"issue": issue, "campaign_id": cid, "line_id": l["line_id"]})

    tables = {"campaign_plan": plan, "id_mapping": mapping, "ad_server": ad_server,
              "dsp": dsp, "verification": verification}
    for i, l in enumerate(lines):
        _emit_line(rng, l, i, issue_by_line.get(l["line_id"]), tables)

    return {
        "campaign_plan": plan,
        "id_mapping": mapping,
        "ad_server": ad_server,
        "dsp": dsp,
        "verification": verification,
        "planted_issues": planted,
    }


def write(out_dir: str | Path, seed: int = SEED) -> list[Path]:
    """Write every table to `<out_dir>/<name>.csv` and return the paths."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, rows in build(seed).items():
        path = out / f"{name}.csv"
        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        paths.append(path)
    return paths

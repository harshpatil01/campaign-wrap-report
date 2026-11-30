"""Static charts for the wrap report, saved as 2x PNGs."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # no screen needed
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

AD_SERVER = "#1f3a5f"
DSP = "#d9822b"
GRID = "#e5e7eb"
TEXT = "#374151"
BAND_REVIEW = "#fde68a"
BAND_INVESTIGATE = "#fecaca"

plt.rcParams.update(
    {
        "font.size": 9,
        "axes.edgecolor": GRID,
        "axes.labelcolor": TEXT,
        "xtick.color": TEXT,
        "ytick.color": TEXT,
        "axes.spines.top": False,
        "axes.spines.right": False,
    }
)


def _thousands(x, _pos):
    return f"{x / 1000:,.0f}k"


def daily_delivery(daily, out: Path) -> Path:
    """Ad server vs DSP impressions per day for one campaign.

    `daily` is a list of (date, ad_server_impressions, dsp_impressions).
    """
    dates = [r[0] for r in daily]
    fig, ax = plt.subplots(figsize=(7.2, 2.6))
    ax.bar(dates, [r[1] for r in daily], color=AD_SERVER, width=0.7, label="Ad server")
    ax.plot(dates, [r[2] for r in daily], color=DSP, linewidth=2, marker="o", markersize=3, label="DSP")
    ax.yaxis.set_major_formatter(_thousands)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0), ncols=2)
    ax.set_ylabel("Impressions per day")
    fig.tight_layout()
    fig.savefig(out, dpi=200)
    plt.close(fig)
    return out


def line_gaps(lines, review_pct: float, investigate_pct: float, out: Path) -> Path:
    """Horizontal bar per line item: gap between DSP and ad server, in %.

    `lines` is a list of (line_label, gap_pct). Shaded bands show the
    Review and Investigate zones from config.toml.
    """
    labels = [l[0] for l in lines][::-1]
    # A line with no DSP data gets no bar, only a note.
    gaps = [max(min(l[1], 25), -25) if l[1] is not None else 0 for l in lines][::-1]
    fig, ax = plt.subplots(figsize=(7.2, 0.3 * len(lines) + 0.75))
    lim = 25
    for sign in (1, -1):
        ax.axvspan(sign * review_pct, sign * investigate_pct, color=BAND_REVIEW, alpha=0.6, lw=0)
        ax.axvspan(sign * investigate_pct, sign * lim, color=BAND_INVESTIGATE, alpha=0.6, lw=0)
    ax.barh(labels, gaps, color=[DSP if g >= 0 else AD_SERVER for g in gaps], height=0.55)
    ax.axvline(0, color=TEXT, linewidth=0.8)
    for y, (g, raw) in enumerate(zip(gaps, [l[1] for l in lines][::-1])):
        text = "no DSP data matched" if raw is None else f"{raw:+.1f}%"
        ax.text(g + (0.6 if g >= 0 else -0.6), y, text, va="center",
                ha="left" if g >= 0 else "right", fontsize=8, color=TEXT)
    ax.set_xlim(-lim, lim)
    ax.set_xlabel("DSP vs ad server impressions (%)   ·   yellow = review, red = investigate")
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(out, dpi=200)
    plt.close(fig)
    return out

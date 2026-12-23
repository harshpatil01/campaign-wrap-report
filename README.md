# Campaign Wrap Report

**Reporting & Discrepancy Reconciliation**

Compare ad server, DSP and verification exports before invoicing. This Python pipeline creates a client PDF and a discrepancy log for review using synthetic campaign data.

**Live dashboard:** [campaign-wrap-report.lovable.app](https://campaign-wrap-report.lovable.app) · Front end built with Lovable

## What needs investigation before billing?

Start with the **Lumen Streaming** sample report below. A missing DSP identifier means the delivery figures cannot be matched reliably. Check the mapping before interpreting the difference. Then compare **Elbe Mobility**, where the reporting dates need investigation.

[![Campaign Wrap Report dashboard showing sample delivery totals](https://harshpatil01.github.io/harshpatil01/views/wrap.jpg)](https://campaign-wrap-report.lovable.app)

**Sample output:** [Brise Home wrap report (PDF)](docs/sample/C006_wrap_report.pdf) · [Lumen Streaming, missing DSP ID (PDF)](docs/sample/C005_wrap_report.pdf) · [Elbe Mobility, date shift (PDF)](docs/sample/C002_wrap_report.pdf) · [Excel discrepancy log](docs/sample/discrepancy_log.xlsx)

| Page 1: KPIs, summary, action list | Page 2: line items and discrepancy check |
| --- | --- |
| ![Wrap report page 1](docs/img/report-page1.png) | ![Wrap report page 2](docs/img/report-page2.png) |

## The problem

After a campaign ends, ad ops compares delivery numbers from the ad server, the DSP and the verification vendor. They never match exactly. A gap of a few percent is normal, but a larger gap, an ID missing from the trafficking sheet, or a report pulled in the wrong timezone has to be found and explained before the client is invoiced. Then someone builds the wrap report by hand.

This project automates both steps on synthetic data.

## What it does

- **Reconciles three platforms per line item.** It matches ad server, DSP and verification data through the trafficking sheet, and lists IDs that the sheet doesn't know instead of dropping them silently.
- **Labels every gap** as OK (under 5%), Review (5 to 10%) or Investigate (over 10%). The thresholds are set in [config.toml](config.toml).
- **Detects a date shift.** It checks whether a DSP report lines up better with the ad server's next day, which is a sign it was pulled in another timezone.
- **Flags under-delivery** (under 95% of booked) and **high invalid traffic** (over 3%).
- **Calculates KPIs and billing:** delivery, CTR, viewability, IVT, DSP spend, eCPM, and billable value (ad server count capped at booked volume).
- **Writes a 2-page PDF per campaign:** KPI tiles, a written summary, a prioritised action list, a daily delivery chart, line results and the discrepancy check.
- **Writes an Excel discrepancy log** for the ops team, with sheets for flags, all lines and unknown IDs.
- **Adds a weekly close-out.** Every Monday a GitHub Action adds one newly ended synthetic campaign, runs it through the same checks, writes its PDF and updates the dashboard data, the way an ops team closes out campaigns as they finish. Finished reports never change; the newest 12 are kept in [docs/closeouts/](docs/closeouts). Commits come from `github-actions[bot]`.

The written summary comes from rules and sentence templates, not AI, so every sentence is based on a number in the data.

## Tech stack

| Part | Tool |
| --- | --- |
| Data engine | DuckDB, with the logic in plain `.sql` files |
| Glue and CLI | Python 3.11+ |
| Charts | matplotlib |
| PDF | Jinja2 HTML template + WeasyPrint |
| Excel | openpyxl |
| Tests and CI | pytest, GitHub Actions |
| Web dashboard | Lovable (React), reads the JSON from `python -m wrap export` |

## Data

All data is **synthetic**, made by [wrap/generate.py](wrap/generate.py) with a fixed seed. It covers 6 fictional advertisers, 30 line items and about 640 daily rows per platform. Six problems are planted on purpose, and an answer key is written next to them. See [data/README.md](data/README.md).

## Run it

Needs Python 3.11 or newer. The PDF step uses WeasyPrint, which needs Pango. On macOS, run `brew install pango` once.

```bash
git clone https://github.com/harshpatil01/campaign-wrap-report.git
cd campaign-wrap-report
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python -m wrap run       # pipeline + reports -> reports/
python -m pytest -q      # tests
python -m wrap generate  # rebuild the synthetic data (same seed, same files)
python -m wrap export    # write web_data/wrap.json for the dashboard
python -m wrap closeout  # add the synthetic campaign that ended last Sunday
```

## How it works

```mermaid
flowchart LR
    A[campaign_plan.csv<br>id_mapping.csv<br>ad_server.csv<br>dsp.csv<br>verification.csv] --> B[01_stage.sql<br>types and IDs]
    B --> C[02_map.sql<br>join via trafficking sheet]
    C --> X[map_exceptions<br>unknown IDs]
    C --> D[03_reconcile.sql<br>gaps + date-shift check]
    D --> E[04_label_gaps.sql<br>OK / Review / Investigate]
    E --> F[05_kpis.sql<br>KPIs, flags, billing]
    F --> G[PDF per campaign]
    F --> H[Excel discrepancy log]
    X --> G
    X --> H
```

`wrap/pipeline.py` loads the CSVs into DuckDB and runs the SQL files in order. Each step is a SQL file you can read on its own.

The gap is `(DSP − ad server) ÷ ad server`. The date-shift check compares each ad server day with the DSP's same day and with its previous day. If the previous day fits more than twice as well, and the same-day error is over 8%, the report is flagged.

## Project structure

```
config.toml          thresholds and billing settings
data/                synthetic input CSVs + answer key
data/closeouts/      inputs for the weekly close-outs
sql/                 the pipeline, one step per file
wrap/
  generate.py        synthetic data generator
  rolling.py         weekly close-outs (one new campaign per week)
  pipeline.py        loads CSVs, runs sql/ in order
  narrative.py       rule-based summary and action list
  charts.py          matplotlib charts (2x PNG)
  report.py          PDF and Excel outputs
  templates/         HTML template for the PDF
tests/               pytest, checked against the answer key
docs/                sample reports and images
```

## Results

On the sample data, the tests confirm:

- All 6 planted problems are caught: the >10% gap, the 5 to 10% gap, the one-day date shift (all 5 lines of that campaign), the typo'd DSP ID, the under-delivered line and the high-IVT line.
- None of the other lines is flagged for the same problems.
- No impressions are lost between the raw export and the final KPIs, and billable volume never exceeds booked.

A full run takes about 12 seconds on a laptop. Most of that time goes into rendering the PDFs.

These results show the logic works on data built to test it. They say nothing about how real platform exports would behave.

## Limitations

- The data is synthetic and cleaner than real exports. Real files have different column names per vendor, extra rows and currency issues.
- The timezone problem is simplified to a whole-day shift. A real offset of a few hours blurs daily numbers rather than moving them.
- Thresholds and the billing rule are one common setup. Real contracts differ by client and vendor.
- Gaps are compared on impressions only. Clicks and spend are reported but not reconciled.
- The tool doesn't pull data from platform APIs. It reads CSV exports.

**Possible next steps:** per-vendor column mapping, click and spend reconciliation, an optional LLM-written summary that is checked against the numbers, and a small web front end for uploading exports.

## What I learned

- **Reconciliation is mostly about joins.** Matching three platforms only works through a mapping table, and the rows that don't match are the interesting ones. Listing them separately, instead of letting a join drop them, is what turns a typo in a trafficking sheet into a visible action item.
- **Look at the size of a gap, not its sign.** A DSP counting 12% less is as much a problem as 12% more, so the labels use `abs()` against thresholds kept in a config file. The ops team can then change the policy without touching code.
- **Totals can match while the days don't.** A report pulled in another timezone shows big daily gaps but a normal total. Comparing each day with the next one is a simple way to catch it.
- **Tests need an answer key.** Planting known problems in synthetic data, and checking the tool finds exactly those and nothing else, made it clear when the logic was right.
- **AI can write the code, but I still need to understand it.** Claude wrote the code for this project. Going through each SQL step until I could explain it was the part that taught me the most.

## Context and authorship

Personal project. The discrepancy check is inspired by a workflow I worked on in digital ad operations. It is rebuilt from scratch on synthetic data and contains no employer code, data, tools or client information.

Built with AI assistance (Claude), which wrote the code and the SQL, including the gap-label query. The web dashboard was generated with Lovable from a written spec. I chose the project and its scope, and each step was explained to me.

## License

MIT

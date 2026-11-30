# Campaign Wrap Report & Discrepancy Check

Turns a finished campaign's platform exports into a reconciled wrap report, and flags every delivery discrepancy between the ad server and the DSP before billing.

> **Status: work in progress.** Milestones 1 to 3 of 4 are done: synthetic data, the SQL reconciliation pipeline, and the PDF and Excel outputs. Full documentation and sample reports come next.

## The problem

After a campaign ends, ad ops compares delivery numbers from the ad server, the DSP and the verification vendor. The numbers never match exactly. A gap of a few percent is normal, but a larger gap, a missing ID or a timezone mix-up has to be found and explained before the client is invoiced. This is usually done by hand in spreadsheets.

## What it does so far

- Generates realistic **synthetic** exports for 6 campaigns and 30 line items, with 6 types of planted problems ([data/README.md](data/README.md)).
- Loads them into **DuckDB** and runs a pipeline of plain SQL files ([sql/](sql/)):
  1. `01_stage.sql` cleans types and IDs
  2. `02_map.sql` joins each platform to its line item through the trafficking sheet and lists unknown IDs
  3. `03_reconcile.sql` compares ad server and DSP per line and per day, and detects date shifts
  4. `04_label_gaps.sql` labels each gap OK / Review / Investigate *(my own exercise, in progress)*
  5. `05_kpis.sql` calculates delivery, CTR, viewability, IVT, spend, eCPM and billable amounts
- Builds one **PDF wrap report per campaign** (`reports/<campaign>_wrap_report.pdf`): KPI tiles, a written summary, a prioritised action list, a daily delivery chart, line item results, the discrepancy check and method notes. The summary is built from rules and templates, not AI, so every sentence comes from a number.
- Builds an **Excel discrepancy log** (`reports/discrepancy_log.xlsx`) for the ops team, with sheets for flags, all lines and unknown IDs.
- Tests check that every planted problem is caught, that clean lines raise no false flags, and that the reports build.

## Run it

Needs Python 3.11 or newer. The PDF step uses WeasyPrint, which needs Pango: on macOS run `brew install pango` once.

```bash
git clone https://github.com/harshpatil01/campaign-wrap-report.git
cd campaign-wrap-report
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python -m wrap run      # run the pipeline on data/, print a summary, write reports/
python -m pytest -q     # run the tests
python -m wrap generate # rebuild the synthetic data (same seed, same files)
```

Thresholds (5% review, 10% investigate, 95% delivery, 3% IVT) live in [config.toml](config.toml).

## Context

Personal project, built with AI assistance (Claude). The discrepancy check is inspired by a workflow I worked on in digital ad operations. It is rebuilt from scratch on synthetic data and contains no employer code, data or tools.

## License

MIT

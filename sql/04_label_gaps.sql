-- 04_label_gaps.sql
-- ============================================================
-- EXERCISE FOR HARSH: write this query yourself.
-- ============================================================
--
-- Goal: give every line item a discrepancy label, the way an ops team
-- would triage it before billing.
--
-- Input tables you can use:
--   recon_line  one row per line: line_id, gap_pct, missing_in_dsp, ...
--   settings    one row with the thresholds from config.toml:
--               review_pct (5.0), investigate_pct (10.0)
--
-- Output: a table called recon_labels with these columns:
--   line_id    VARCHAR
--   gap_pct    DOUBLE   (copy it from recon_line)
--   gap_label  VARCHAR  one of 'OK', 'Review', 'Investigate'
--
-- Rules:
--   1. Look at the SIZE of the gap, not its direction: -12% is as bad as +12%.
--   2. size over investigate_pct                 -> 'Investigate'
--   3. size from review_pct up to investigate_pct -> 'Review'
--   4. anything smaller                           -> 'OK'
--   5. if gap_pct is NULL (no ad server data), use 'Investigate'.
--   6. read the thresholds from the settings table, don't type 5 and 10.
--
-- Hints: CASE WHEN ... THEN ... END, abs(), CROSS JOIN settings.
--
-- Check your work:
--   1. Remove the @pytest.mark.xfail line above test_gap_labels in
--      tests/test_pipeline.py
--   2. Run: pytest -k gap_labels
--
-- Until you write it, this placeholder runs so the rest of the pipeline
-- still works. Every label stays NULL.

CREATE OR REPLACE TABLE recon_labels AS
SELECT
    line_id,
    gap_pct,
    CAST(NULL AS VARCHAR) AS gap_label
FROM recon_line;

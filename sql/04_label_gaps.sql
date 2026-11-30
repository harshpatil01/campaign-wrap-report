-- 04_label_gaps.sql
-- Give every line item a discrepancy label, the way an ops team would
-- triage it before billing: OK, Review or Investigate.
--
-- Rules (thresholds come from config.toml via the settings table):
--   size of gap over investigate_pct (10%)      -> Investigate
--   size of gap from review_pct (5%) up to 10%  -> Review
--   anything smaller                            -> OK
--   no gap at all (no ad server data)           -> Investigate
--
-- abs() is used because direction doesn't matter for triage:
-- -12% is as bad as +12%.

CREATE OR REPLACE TABLE recon_labels AS
SELECT
    r.line_id,
    r.gap_pct,
    CASE
        WHEN r.gap_pct IS NULL                  THEN 'Investigate'
        WHEN abs(r.gap_pct) > s.investigate_pct THEN 'Investigate'
        WHEN abs(r.gap_pct) >= s.review_pct     THEN 'Review'
        ELSE 'OK'
    END AS gap_label
FROM recon_line r
CROSS JOIN settings s;

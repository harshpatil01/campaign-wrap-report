-- 03_reconcile.sql
-- Compare ad server and DSP delivery for each line item.
--
-- gap_pct = (DSP - ad server) / ad server * 100
-- A positive gap means the DSP counted more impressions than the ad server,
-- which is the usual direction (the DSP counts an ad when it's served, the
-- ad server when it's rendered).

-- Day by day, both platforms side by side. A day missing on one side counts as 0.
CREATE OR REPLACE TABLE recon_daily AS
WITH a AS (
    SELECT line_id, date, sum(impressions) AS imps, sum(clicks) AS clicks
    FROM ad_server_by_line GROUP BY ALL
), d AS (
    SELECT line_id, date, sum(impressions) AS imps, sum(clicks) AS clicks
    FROM dsp_by_line GROUP BY ALL
)
SELECT
    coalesce(a.line_id, d.line_id) AS line_id,
    coalesce(a.date, d.date)       AS date,
    coalesce(a.imps, 0)            AS ad_server_impressions,
    coalesce(d.imps, 0)            AS dsp_impressions,
    coalesce(a.clicks, 0)          AS ad_server_clicks,
    coalesce(d.clicks, 0)          AS dsp_clicks
FROM a
FULL OUTER JOIN d ON a.line_id = d.line_id AND a.date = d.date;

-- Date-shift check.
-- If a DSP report was pulled in another timezone, its days don't line up
-- with the ad server's. Totals still match, but day-level numbers jump
-- around. Test: compare each ad server day with the DSP's PREVIOUS day.
-- If that fits far better than the same day, the DSP dates are shifted.
CREATE OR REPLACE TABLE recon_date_shift AS
WITH same_day AS (
    SELECT line_id,
           sum(abs(dsp_impressions - ad_server_impressions)) / nullif(sum(ad_server_impressions), 0) AS err
    FROM recon_daily GROUP BY line_id
), shifted AS (
    SELECT a.line_id,
           sum(abs(d.dsp_impressions - a.ad_server_impressions)) / nullif(sum(a.ad_server_impressions), 0) AS err
    FROM recon_daily a
    JOIN recon_daily d ON d.line_id = a.line_id AND d.date + INTERVAL 1 DAY = a.date
    WHERE a.ad_server_impressions > 0 AND d.dsp_impressions > 0
    GROUP BY a.line_id
)
SELECT
    s.line_id,
    round(s.err * 100, 1)  AS same_day_error_pct,
    round(t.err * 100, 1)  AS shifted_day_error_pct,
    coalesce(s.err > 0.08 AND t.err < s.err / 2, false) AS date_shift_suspected
FROM same_day s
LEFT JOIN shifted t USING (line_id);

-- One row per line item: totals and the gap.
CREATE OR REPLACE TABLE recon_line AS
SELECT
    p.campaign_id,
    p.line_id,
    coalesce(sum(r.ad_server_impressions), 0) AS ad_server_impressions,
    coalesce(sum(r.dsp_impressions), 0)       AS dsp_impressions,
    coalesce(sum(r.ad_server_clicks), 0)      AS ad_server_clicks,
    coalesce(sum(r.dsp_clicks), 0)            AS dsp_clicks,
    round(
        (sum(r.dsp_impressions) - sum(r.ad_server_impressions)) * 100.0
        / nullif(sum(r.ad_server_impressions), 0), 2
    ) AS gap_pct,
    coalesce(sum(r.dsp_impressions), 0) = 0   AS missing_in_dsp,
    coalesce(any_value(s.date_shift_suspected), false) AS date_shift_suspected,
    -- Which timezone the DSP said it used, to explain a shift in the report.
    (SELECT string_agg(DISTINCT report_timezone, ', ')
       FROM dsp_by_line x WHERE x.line_id = p.line_id) AS dsp_report_timezone
FROM stg_plan p
LEFT JOIN recon_daily r ON r.line_id = p.line_id
LEFT JOIN recon_date_shift s ON s.line_id = p.line_id
GROUP BY p.campaign_id, p.line_id;

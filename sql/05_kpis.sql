-- 05_kpis.sql
-- The numbers that go into the wrap report, per line item and per campaign.
--
-- Delivery and clicks come from the ad server (the billing source).
-- Spend comes from the DSP (what was actually paid for media).
-- Viewability and invalid traffic (IVT) come from the verification vendor.

CREATE OR REPLACE TABLE line_kpis AS
WITH v AS (
    SELECT line_id,
           sum(measured_impressions) AS measured,
           sum(viewable_impressions) AS viewable,
           sum(ivt_impressions)      AS ivt
    FROM verification_by_line GROUP BY line_id
), spend AS (
    SELECT line_id, sum(spend_eur) AS spend_eur
    FROM dsp_by_line GROUP BY line_id
)
SELECT
    p.campaign_id,
    p.advertiser,
    p.line_id,
    p.format,
    p.start_date,
    p.end_date,
    p.booked_impressions,
    r.ad_server_impressions                                        AS delivered_impressions,
    round(r.ad_server_impressions * 100.0 / p.booked_impressions, 1) AS delivery_pct,
    r.ad_server_clicks                                             AS clicks,
    round(r.ad_server_clicks * 100.0 / nullif(r.ad_server_impressions, 0), 3) AS ctr_pct,
    p.ctr_target_pct,
    round(v.viewable * 100.0 / nullif(v.measured, 0), 1)          AS viewability_pct,
    p.viewability_target_pct,
    round(v.ivt * 100.0 / nullif(v.measured, 0), 2)               AS ivt_pct,
    p.budget_eur,
    round(coalesce(spend.spend_eur, 0), 2)                         AS dsp_spend_eur,
    round(coalesce(spend.spend_eur, 0) * 1000.0
          / nullif(r.dsp_impressions, 0), 2)                       AS ecpm_eur,
    -- Billing: ad server count, capped at what was booked.
    least(r.ad_server_impressions, p.booked_impressions)           AS billable_impressions,
    round(least(r.ad_server_impressions, p.booked_impressions) * p.cpm_eur / 1000, 2) AS billable_eur,
    r.dsp_impressions,
    r.gap_pct,
    l.gap_label,
    r.missing_in_dsp,
    r.date_shift_suspected,
    r.dsp_report_timezone,
    r.ad_server_impressions * 100.0 / p.booked_impressions < s.underdelivery_pct AS underdelivered,
    v.ivt * 100.0 / nullif(v.measured, 0) > s.ivt_max_pct          AS high_ivt
FROM stg_plan p
JOIN recon_line r   USING (line_id)
LEFT JOIN recon_labels l USING (line_id)
LEFT JOIN v         USING (line_id)
LEFT JOIN spend     USING (line_id)
CROSS JOIN settings s
ORDER BY p.campaign_id, p.line_id;

CREATE OR REPLACE TABLE campaign_kpis AS
SELECT
    campaign_id,
    any_value(advertiser)                    AS advertiser,
    min(start_date)                          AS start_date,
    max(end_date)                            AS end_date,
    count(*)                                 AS line_items,
    sum(booked_impressions)                  AS booked_impressions,
    sum(delivered_impressions)               AS delivered_impressions,
    round(sum(delivered_impressions) * 100.0 / sum(booked_impressions), 1) AS delivery_pct,
    round(sum(clicks) * 100.0 / nullif(sum(delivered_impressions), 0), 3)  AS ctr_pct,
    sum(budget_eur)                          AS budget_eur,
    round(sum(dsp_spend_eur), 2)             AS dsp_spend_eur,
    round(sum(billable_eur), 2)              AS billable_eur,
    count(*) FILTER (WHERE gap_label = 'Investigate') AS lines_to_investigate,
    count(*) FILTER (WHERE gap_label = 'Review')      AS lines_to_review,
    count(*) FILTER (WHERE missing_in_dsp)            AS lines_missing_in_dsp,
    count(*) FILTER (WHERE date_shift_suspected)      AS lines_date_shifted,
    count(*) FILTER (WHERE underdelivered)            AS lines_underdelivered,
    count(*) FILTER (WHERE high_ivt)                  AS lines_high_ivt
FROM line_kpis
GROUP BY campaign_id
ORDER BY campaign_id;

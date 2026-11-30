-- 01_stage.sql
-- Clean the raw exports into typed staging tables.
-- The raw_* tables are loaded straight from the CSVs by wrap/pipeline.py.
-- Here we only fix types and tidy IDs. No business logic yet.

CREATE OR REPLACE TABLE stg_plan AS
SELECT
    trim(campaign_id)                AS campaign_id,
    trim(advertiser)                 AS advertiser,
    upper(trim(line_id))             AS line_id,
    trim(format)                     AS format,
    CAST(start_date AS DATE)         AS start_date,
    CAST(end_date AS DATE)           AS end_date,
    CAST(booked_impressions AS BIGINT) AS booked_impressions,
    CAST(cpm_eur AS DOUBLE)          AS cpm_eur,
    CAST(budget_eur AS DOUBLE)       AS budget_eur,
    CAST(ctr_target_pct AS DOUBLE)   AS ctr_target_pct,
    CAST(viewability_target_pct AS DOUBLE) AS viewability_target_pct
FROM raw_campaign_plan;

CREATE OR REPLACE TABLE stg_mapping AS
SELECT
    upper(trim(line_id))                 AS line_id,
    upper(trim(ad_server_placement_id))  AS ad_server_placement_id,
    upper(trim(dsp_line_id))             AS dsp_line_id
FROM raw_id_mapping;

CREATE OR REPLACE TABLE stg_ad_server AS
SELECT
    CAST(date AS DATE)            AS date,
    upper(trim(placement_id))     AS placement_id,
    CAST(impressions AS BIGINT)   AS impressions,
    CAST(clicks AS BIGINT)        AS clicks
FROM raw_ad_server;

-- The DSP calls its date column report_date and also tells us which
-- timezone the report was pulled in. We keep that column: 03_reconcile.sql
-- uses it to explain a date shift when it finds one.
CREATE OR REPLACE TABLE stg_dsp AS
SELECT
    CAST(report_date AS DATE)     AS date,
    upper(trim(dsp_line_id))      AS dsp_line_id,
    trim(report_timezone)         AS report_timezone,
    CAST(impressions AS BIGINT)   AS impressions,
    CAST(clicks AS BIGINT)        AS clicks,
    CAST(spend_eur AS DOUBLE)     AS spend_eur
FROM raw_dsp;

CREATE OR REPLACE TABLE stg_verification AS
SELECT
    CAST(date AS DATE)                    AS date,
    upper(trim(placement_id))             AS placement_id,
    CAST(measured_impressions AS BIGINT)  AS measured_impressions,
    CAST(viewable_impressions AS BIGINT)  AS viewable_impressions,
    CAST(ivt_impressions AS BIGINT)       AS ivt_impressions
FROM raw_verification;

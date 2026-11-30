-- 02_map.sql
-- Put every platform's numbers onto the same line item, using the
-- trafficking sheet (stg_mapping) as the bridge.
--
-- Rows that can't be matched are NOT dropped silently. They go into
-- map_exceptions so the report can show them.

-- Ad server rows, labelled with their line item.
CREATE OR REPLACE TABLE ad_server_by_line AS
SELECT m.line_id, a.date, a.impressions, a.clicks
FROM stg_ad_server a
JOIN stg_mapping m ON m.ad_server_placement_id = a.placement_id;

-- DSP rows, labelled with their line item.
CREATE OR REPLACE TABLE dsp_by_line AS
SELECT m.line_id, d.date, d.report_timezone, d.impressions, d.clicks, d.spend_eur
FROM stg_dsp d
JOIN stg_mapping m ON m.dsp_line_id = d.dsp_line_id;

-- Verification rows, labelled with their line item.
CREATE OR REPLACE TABLE verification_by_line AS
SELECT m.line_id, v.date, v.measured_impressions, v.viewable_impressions, v.ivt_impressions
FROM stg_verification v
JOIN stg_mapping m ON m.ad_server_placement_id = v.placement_id;

-- Anything an ops person would need to chase: IDs in an export that the
-- trafficking sheet doesn't know about.
CREATE OR REPLACE TABLE map_exceptions AS
SELECT 'dsp' AS source, d.dsp_line_id AS unknown_id,
       count(*) AS rows, sum(d.impressions) AS impressions, round(sum(d.spend_eur), 2) AS spend_eur
FROM stg_dsp d
LEFT JOIN stg_mapping m ON m.dsp_line_id = d.dsp_line_id
WHERE m.line_id IS NULL
GROUP BY d.dsp_line_id
UNION ALL
SELECT 'ad_server', a.placement_id, count(*), sum(a.impressions), NULL
FROM stg_ad_server a
LEFT JOIN stg_mapping m ON m.ad_server_placement_id = a.placement_id
WHERE m.line_id IS NULL
GROUP BY a.placement_id
UNION ALL
SELECT 'verification', v.placement_id, count(*), sum(v.measured_impressions), NULL
FROM stg_verification v
LEFT JOIN stg_mapping m ON m.ad_server_placement_id = v.placement_id
WHERE m.line_id IS NULL
GROUP BY v.placement_id;

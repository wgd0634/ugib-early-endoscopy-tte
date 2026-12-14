-- ============================================================
-- MIMIC-IV v3 part 2: wide table export and audits
-- ============================================================
DROP TABLE IF EXISTS ugib3m.wide;
CREATE TABLE ugib3m.wide AS
SELECT a.stay_id, a.subject_id, a.hadm_id, a.primary_dx,
       a.egd_min, a.egd_time,
       CASE WHEN a.egd_min IS NOT NULL AND a.egd_min<=1440 THEN 1 ELSE 0 END AS egd24,
       a.mgbs, a.age, a.gender, a.race5, a.bun, a.hgb, a.min_sbp, a.max_hr,
       a.creatinine, a.inr, a.platelets, a.albumin, a.lactate, a.gcs,
       a.vasopressor, a.inv_mv, a.cirrhosis, a.chf, a.diabetes, a.variceal,
       a.death_hosp, a.death_30d, a.followup_min
FROM ugib3m.assembled a;

SELECT mgbs>=12 AS t12, mgbs>=10 AS t10, mgbs>=8 AS t8,
       COUNT(*) n,
       COUNT(*) FILTER (WHERE egd_min IS NOT NULL) egd,
       COUNT(*) FILTER (WHERE egd_min<=360) e6,
       COUNT(*) FILTER (WHERE egd_min<=1440) e24,
       SUM(death_hosp) d_hosp, SUM(death_30d) d_30d,
       ROUND(AVG(vasopressor)*100,1) vaso_pct,
       ROUND(AVG(inv_mv)*100,1) mv_pct
FROM ugib3m.wide WHERE mgbs IS NOT NULL
GROUP BY 1,2,3 ORDER BY 1,2,3;

SELECT COUNT(*) AS n_primary_dx FROM ugib3m.wide WHERE primary_dx=1 AND mgbs>=10;

\copy (SELECT * FROM ugib3m.wide) TO 'mimic_wide_v3.csv' WITH (FORMAT csv, HEADER true)

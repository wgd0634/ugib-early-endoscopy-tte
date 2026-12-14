-- ============================================================
-- eICU v3 part 2: variceal flag, wide table export, audits
-- The clone-censor-weight long table is now built in Python so that the
-- censoring rules (with and without truncation at 24 h) can be varied
-- without rebuilding the database.
-- ============================================================

CREATE TABLE ugib3.varices AS
SELECT DISTINCT patientunitstayid, 1 AS variceal
FROM public.diagnosis
WHERE diagnosisstring = 'gastrointestinal|GI bleeding / PUD|upper GI bleeding|varices';

DROP TABLE IF EXISTS ugib3.wide;
CREATE TABLE ugib3.wide AS
SELECT a.patientunitstayid, a.hospitalid, a.death, a.primary_dx,
       a.first_egd,
       CASE WHEN a.first_egd IS NOT NULL AND a.first_egd<=1440 THEN 1 ELSE 0 END AS egd24,
       a.mgbs, a.age, a.gender, a.ethnicity, a.unittype,
       a.bun, a.hgb, a.min_sbp, a.max_hr, a.creatinine, a.inr,
       a.platelets, a.albumin, a.lactate, a.gcs,
       a.apachescore, a.predictedicumortality,
       a.vasopressor, a.inv_mv, a.cirrhosis, a.chf, a.diabetes,
       COALESCE(v.variceal,0) AS variceal,
       a.unitdischargeoffset, a.hospitaldischargeoffset
FROM ugib3.assembled a
LEFT JOIN ugib3.varices v ON v.patientunitstayid=a.patientunitstayid;

-- audits
SELECT mgbs>=12 AS t12, mgbs>=10 AS t10, mgbs>=8 AS t8,
       COUNT(*) n,
       COUNT(*) FILTER (WHERE first_egd IS NOT NULL) egd,
       COUNT(*) FILTER (WHERE first_egd<=360) e6,
       COUNT(*) FILTER (WHERE first_egd<=1440) e24,
       SUM(death) deaths,
       ROUND(AVG(vasopressor)*100,1) vaso_pct,
       ROUND(AVG(inv_mv)*100,1) mv_pct
FROM ugib3.wide WHERE mgbs IS NOT NULL
GROUP BY 1,2,3 ORDER BY 1,2,3;

SELECT COUNT(*) AS n_primary_dx FROM ugib3.wide WHERE primary_dx=1 AND mgbs>=10;

\copy (SELECT * FROM ugib3.wide) TO 'eicu_wide_v3.csv' WITH (FORMAT csv, HEADER true)

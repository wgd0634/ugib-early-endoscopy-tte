-- ============================================================
-- MIMIC-IV UGIB target trial, rebuild v4 (schema ugib4m)
-- Changes vs v3:
--  (1) Haemoglobin scored with the ORIGINAL Glasgow-Blatchford
--      weights (men 0/1/3/6, women 0/1/6).
--  (2) Exposure-ascertainment flag: upper GI endoscopy recorded in
--      procedures_icd but with no minute-level timestamp in
--      procedureevents cannot be assigned to either strategy.
--  (3) Process and secondary outcomes added (PRBC, PPI, octreotide,
--      endoscopic haemostasis, arterial embolisation, surgery,
--      28-day ICU-free / ventilator-free / vasopressor-free days).
-- ============================================================
DROP SCHEMA IF EXISTS ugib4m CASCADE;
CREATE SCHEMA ugib4m;

-- 1. endoscopy recorded in procedures_icd (no timestamp available)
CREATE TABLE ugib4m.egd_icd AS
WITH codes AS (
  SELECT 9 AS v, '4513' AS c UNION ALL SELECT 9,'4413' UNION ALL SELECT 9,'4223'
  UNION ALL SELECT 9,'4412' UNION ALL SELECT 9,'4411' UNION ALL SELECT 9,'4414'
  UNION ALL SELECT 9,'4516'
  UNION ALL SELECT 10,'0DJ00ZZ' UNION ALL SELECT 10,'0DJ03ZZ'
  UNION ALL SELECT 10,'0DJ04ZZ' UNION ALL SELECT 10,'0DJ07ZZ'
  UNION ALL SELECT 10,'0DJ08ZZ' UNION ALL SELECT 10,'0DJ0XZZ'
)
SELECT p.hadm_id, 1 AS egd_icd
FROM mimiciv_hosp.procedures_icd p
JOIN codes c ON c.v = p.icd_version AND c.c = p.icd_code
GROUP BY p.hadm_id;

-- 2. assembled with corrected haemoglobin scoring
CREATE TABLE ugib4m.assembled AS
WITH s AS (
  SELECT a.*, COALESCE(ei.egd_icd,0) AS egd_icd
  FROM ugib3m.assembled a
  LEFT JOIN ugib4m.egd_icd ei ON ei.hadm_id = a.hadm_id
)
SELECT s.*,
  (CASE WHEN bun IS NULL THEN NULL WHEN bun<18.2 THEN 0 WHEN bun<22.4 THEN 2
        WHEN bun<28.0 THEN 3 WHEN bun<70.0 THEN 4 ELSE 6 END)
  + CASE WHEN hgb IS NULL THEN NULL
         WHEN s.gender='M' THEN CASE WHEN hgb>=13 THEN 0 WHEN hgb>=12 THEN 1
                                     WHEN hgb>=10 THEN 3 ELSE 6 END
         ELSE CASE WHEN hgb>=12 THEN 0 WHEN hgb>=10 THEN 1 ELSE 6 END END
  + CASE WHEN min_sbp IS NULL THEN NULL WHEN min_sbp>=110 THEN 0 WHEN min_sbp>=100 THEN 1
         WHEN min_sbp>=90 THEN 2 ELSE 3 END
  + CASE WHEN max_hr IS NULL THEN NULL WHEN max_hr>=100 THEN 1 ELSE 0 END
  + 2*cirrhosis + 2*chf AS mgbs_orig_hgb,
  CASE WHEN s.dod IS NOT NULL AND s.dod <= s.intime + INTERVAL '28 days'
       THEN 1 ELSE 0 END AS death_28d
FROM s;

-- 3. process measures, first 24 h
CREATE TABLE ugib4m.process AS
WITH prbc AS (
  SELECT b.stay_id, SUM(i.amount) AS prbc_ml_24h
  FROM ugib3m.base b
  JOIN mimiciv_icu.inputevents i ON i.stay_id = b.stay_id
  WHERE i.itemid IN (225168,226368,227070)
    AND i.amountuom = 'mL'
    AND i.starttime BETWEEN b.intime AND b.intime + INTERVAL '24 hours'
  GROUP BY b.stay_id
), ppi AS (
  SELECT b.stay_id, 1 AS ppi_24h
  FROM ugib3m.base b
  JOIN mimiciv_icu.inputevents i ON i.stay_id = b.stay_id
  WHERE i.itemid IN (225910,227694,229615)
    AND i.starttime BETWEEN b.intime AND b.intime + INTERVAL '24 hours'
  GROUP BY b.stay_id
), oct AS (
  SELECT b.stay_id, 1 AS octreotide_24h
  FROM ugib3m.base b
  JOIN mimiciv_icu.inputevents i ON i.stay_id = b.stay_id
  WHERE i.itemid = 225155
    AND i.starttime BETWEEN b.intime AND b.intime + INTERVAL '24 hours'
  GROUP BY b.stay_id
), ppih AS (
  SELECT b.stay_id, 1 AS ppi_any
  FROM ugib3m.base b
  JOIN mimiciv_hosp.prescriptions r ON r.hadm_id = b.hadm_id
  WHERE r.drug ILIKE '%prazole%'
  GROUP BY b.stay_id
), octh AS (
  SELECT b.stay_id, 1 AS octreotide_any
  FROM ugib3m.base b
  JOIN mimiciv_hosp.prescriptions r ON r.hadm_id = b.hadm_id
  WHERE r.drug ILIKE '%octreotide%' OR r.drug ILIKE '%somatostatin%'
  GROUP BY b.stay_id
)
SELECT b.stay_id,
       COALESCE(prbc.prbc_ml_24h,0) AS prbc_ml_24h,
       ROUND((COALESCE(prbc.prbc_ml_24h,0)/300.0)::numeric,2) AS prbc_units_24h,
       COALESCE(ppi.ppi_24h,0) AS ppi_24h,
       COALESCE(oct.octreotide_24h,0) AS octreotide_24h,
       COALESCE(ppih.ppi_any,0) AS ppi_any,
       COALESCE(octh.octreotide_any,0) AS octreotide_any
FROM ugib3m.base b
LEFT JOIN prbc ON prbc.stay_id=b.stay_id
LEFT JOIN ppi  ON ppi.stay_id =b.stay_id
LEFT JOIN oct  ON oct.stay_id =b.stay_id
LEFT JOIN ppih ON ppih.stay_id=b.stay_id
LEFT JOIN octh ON octh.stay_id=b.stay_id;

-- 4. haemostatic interventions (whole admission)
CREATE TABLE ugib4m.haemostasis AS
WITH endo AS (
  SELECT b.stay_id, 1 AS endo_haemostasis
  FROM ugib3m.base b
  JOIN mimiciv_hosp.procedures_icd p ON p.hadm_id = b.hadm_id
  WHERE p.icd_code IN ('4443','4233')
  GROUP BY b.stay_id
), tae AS (
  SELECT b.stay_id, 1 AS arterial_embolisation
  FROM ugib3m.base b
  JOIN mimiciv_hosp.procedures_icd p ON p.hadm_id = b.hadm_id
  WHERE p.icd_code IN ('04L23DZ','04L23ZZ','04L33DZ','04L43DZ','04L43ZZ',
                       '04L53DZ','04L53ZZ')
  GROUP BY b.stay_id
), surg AS (
  SELECT b.stay_id, 1 AS surgery_haemostasis
  FROM ugib3m.base b
  JOIN mimiciv_hosp.procedures_icd p ON p.hadm_id = b.hadm_id
  WHERE p.icd_code IN ('4441','4442','435','436','437','438','439',
                       '0DB60ZZ','0DB90ZZ')
  GROUP BY b.stay_id
)
SELECT b.stay_id,
       COALESCE(endo.endo_haemostasis,0) AS endo_haemostasis,
       COALESCE(tae.arterial_embolisation,0) AS arterial_embolisation,
       COALESCE(surg.surgery_haemostasis,0) AS surgery_haemostasis
FROM ugib3m.base b
LEFT JOIN endo ON endo.stay_id=b.stay_id
LEFT JOIN tae  ON tae.stay_id =b.stay_id
LEFT JOIN surg ON surg.stay_id=b.stay_id;

-- 5. organ-support-free days to day 28
CREATE TABLE ugib4m.freedays AS
WITH vent AS (
  SELECT b.stay_id,
         SUM(EXTRACT(EPOCH FROM (LEAST(COALESCE(v.endtime, b.intime + INTERVAL '28 days'),
                                       b.intime + INTERVAL '28 days')
                                  - GREATEST(v.starttime, b.intime)))/86400.0) AS vent_days
  FROM ugib3m.base b
  JOIN mimiciv_derived.ventilation v ON v.stay_id = b.stay_id
  WHERE v.ventilation_status = 'InvasiveVent'
    AND v.starttime < b.intime + INTERVAL '28 days'
  GROUP BY b.stay_id
), vaso AS (
  SELECT b.stay_id,
         SUM(EXTRACT(EPOCH FROM (LEAST(i.endtime, b.intime + INTERVAL '28 days')
                                  - GREATEST(i.starttime, b.intime)))/86400.0) AS vaso_days
  FROM ugib3m.base b
  JOIN mimiciv_icu.inputevents i ON i.stay_id = b.stay_id
  WHERE i.itemid IN (221906,221289,221749,222315,221662,229630,229632,229617)
    AND i.endtime IS NOT NULL AND i.endtime > i.starttime
    AND i.starttime < b.intime + INTERVAL '28 days'
  GROUP BY b.stay_id
)
SELECT b.stay_id,
       EXTRACT(EPOCH FROM (LEAST(b.outtime, b.intime + INTERVAL '28 days')
                           - b.intime))/86400.0 AS icu_days_28,
       COALESCE(vent.vent_days,0) AS vent_days_28,
       COALESCE(vaso.vaso_days,0) AS vaso_days_28
FROM ugib3m.base b
LEFT JOIN vent ON vent.stay_id = b.stay_id
LEFT JOIN vaso ON vaso.stay_id = b.stay_id;

-- 6. final wide table
CREATE TABLE ugib4m.wide AS
SELECT a.subject_id, a.hadm_id, a.stay_id, a.intime, a.outtime,
       a.primary_dx, a.egd_min, a.egd_time,
       CASE WHEN a.egd_min IS NOT NULL AND a.egd_min<=1440 THEN 1 ELSE 0 END AS egd24,
       a.mgbs_orig_hgb AS mgbs, a.mgbs AS mgbs_v3compressed,
       a.egd_icd,
       a.age, a.gender, a.race5,
       a.bun, a.hgb, a.min_sbp, a.max_hr, a.creatinine, a.inr,
       a.platelets, a.albumin, a.lactate, a.gcs,
       a.vasopressor, a.inv_mv, a.cirrhosis, a.chf, a.diabetes, a.variceal,
       a.death_hosp, a.death_30d, a.death_28d, a.followup_min,
       p.prbc_ml_24h, p.prbc_units_24h, p.ppi_24h, p.octreotide_24h,
       p.ppi_any, p.octreotide_any,
       h.endo_haemostasis, h.arterial_embolisation, h.surgery_haemostasis,
       f.icu_days_28, f.vent_days_28, f.vaso_days_28,
       CASE WHEN a.death_28d = 1 THEN 0
            ELSE GREATEST(0, 28 - LEAST(28, COALESCE(f.icu_days_28,0))) END AS icu_free_days_28,
       CASE WHEN a.death_28d = 1 THEN 0
            ELSE GREATEST(0, 28 - LEAST(28, COALESCE(f.vent_days_28,0))) END AS vent_free_days_28,
       CASE WHEN a.death_28d = 1 THEN 0
            ELSE GREATEST(0, 28 - LEAST(28, COALESCE(f.vaso_days_28,0))) END AS vaso_free_days_28
FROM ugib4m.assembled a
LEFT JOIN ugib4m.process p     ON p.stay_id = a.stay_id
LEFT JOIN ugib4m.haemostasis h ON h.stay_id = a.stay_id
LEFT JOIN ugib4m.freedays f    ON f.stay_id = a.stay_id;

-- audits
SELECT COUNT(*) AS n_total FROM ugib4m.wide;
SELECT COUNT(*) FILTER (WHERE mgbs IS NOT NULL) AS mgbs_computable,
       COUNT(*) FILTER (WHERE mgbs>=12) AS ge12,
       COUNT(*) FILTER (WHERE mgbs>=10) AS ge10,
       COUNT(*) FILTER (WHERE mgbs>=14) AS ge14
FROM ugib4m.wide;
SELECT COUNT(*) AS n_ge12,
       COUNT(*) FILTER (WHERE egd_min IS NOT NULL) AS ts,
       COUNT(*) FILTER (WHERE egd_min<=360) AS egd6h,
       COUNT(*) FILTER (WHERE egd_min<=1440) AS egd24h,
       COUNT(*) FILTER (WHERE egd_icd=1 AND egd_min IS NULL) AS icd_only,
       SUM(death_hosp) AS deaths_hosp, SUM(death_28d) AS deaths_28d
FROM ugib4m.wide WHERE mgbs>=12;
SELECT COUNT(*) AS n_ge10,
       COUNT(*) FILTER (WHERE egd_min IS NOT NULL) AS ts,
       COUNT(*) FILTER (WHERE egd_min<=360) AS egd6h,
       COUNT(*) FILTER (WHERE egd_icd=1 AND egd_min IS NULL) AS icd_only,
       SUM(death_hosp) AS deaths_hosp
FROM ugib4m.wide WHERE mgbs>=10;
SELECT ROUND(AVG(prbc_units_24h),2) AS mean_prbc_units,
       ROUND(AVG(ppi_24h)*100,1) AS ppi24_pct,
       ROUND(AVG(octreotide_24h)*100,1) AS oct24_pct,
       ROUND(AVG(endo_haemostasis)*100,1) AS endo_haem_pct,
       ROUND(AVG(arterial_embolisation)*100,1) AS tae_pct,
       ROUND(AVG(surgery_haemostasis)*100,1) AS surg_pct,
       ROUND(AVG(icu_free_days_28),1) AS mean_icu_free
FROM ugib4m.wide WHERE mgbs>=12;

\copy (SELECT * FROM ugib4m.wide) TO 'mimic_wide_v4.csv' WITH (FORMAT csv, HEADER true)

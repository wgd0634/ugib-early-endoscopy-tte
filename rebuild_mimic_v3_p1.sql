-- ============================================================
-- MIMIC-IV UGIB target trial, rebuild v3 (schema ugib3m)
-- Fixes: BUN scored in mg/dL, fixed baseline window that does not
--        cross time zero, broader vasopressor ascertainment, age,
--        principal-diagnosis flag.
-- ============================================================
DROP SCHEMA IF EXISTS ugib3m CASCADE;
CREATE SCHEMA ugib3m;

-- 1. base
CREATE TABLE ugib3m.base AS
WITH pdx AS (
  SELECT s.stay_id,
         MAX(CASE WHEN d.seq_num=1 AND d.icd_code IN (
               '5780','5781','5789','K920','K921','K922',
               '53100','53101','53110','53111','53120','53121','53140','53141',
               '53200','53201','53210','53211','53220','53221','53240','53241',
               '53300','53301','53310','53311','53340','53341',
               '53400','53401','53410','53411','53440','53441',
               '4560','45620','I850','I851') THEN 1 ELSE 0 END) AS primary_dx
  FROM ugib_mimic.stays s
  JOIN mimiciv_hosp.diagnoses_icd d ON d.hadm_id = s.hadm_id
  WHERE s.rn = 1
  GROUP BY s.stay_id
)
SELECT s.subject_id, s.hadm_id, s.stay_id, s.intime, s.outtime,
       p.gender, a.race, a.admittime, a.deathtime, a.hospital_expire_flag,
       p.dod,
       p.anchor_age + (EXTRACT(YEAR FROM a.admittime)::int - p.anchor_year) AS age,
       CASE WHEN a.hospital_expire_flag=1 THEN 1 ELSE 0 END AS death_hosp,
       CASE WHEN p.dod IS NOT NULL AND p.dod <= a.admittime + INTERVAL '30 days'
            THEN 1 ELSE 0 END AS death_30d,
       EXTRACT(EPOCH FROM (COALESCE(a.deathtime, a.admittime + INTERVAL '365 days')
                           - s.intime))/60.0 AS followup_min,
       COALESCE(pdx.primary_dx,0) AS primary_dx
FROM ugib_mimic.stays s
JOIN mimiciv_hosp.patients p ON p.subject_id = s.subject_id
JOIN mimiciv_hosp.admissions a ON a.hadm_id = s.hadm_id
LEFT JOIN pdx ON pdx.stay_id = s.stay_id
WHERE s.rn = 1;

-- 2. first EGD
CREATE TABLE ugib3m.egd_first AS
SELECT b.stay_id, MIN(pe.starttime) AS egd_time,
       EXTRACT(EPOCH FROM (MIN(pe.starttime) - b.intime))/60.0 AS egd_min
FROM ugib3m.base b
JOIN mimiciv_icu.procedureevents pe ON pe.stay_id = b.stay_id
WHERE pe.itemid = 225439
GROUP BY b.stay_id, b.intime;

-- 3. baseline cutoff: [intime-24h, min(intime+60min, egd-1min)]
CREATE TABLE ugib3m.cut AS
SELECT b.stay_id, b.hadm_id, b.intime, e.egd_time, e.egd_min,
       b.intime - INTERVAL '1440 minutes' AS lo,
       CASE WHEN e.egd_time IS NULL THEN b.intime + INTERVAL '60 minutes'
            ELSE LEAST(b.intime + INTERVAL '60 minutes', e.egd_time - INTERVAL '1 minute')
       END AS hi
FROM ugib3m.base b
LEFT JOIN ugib3m.egd_first e ON e.stay_id = b.stay_id;

-- 4. baseline labs
CREATE TABLE ugib3m.labs AS
WITH r AS (
  SELECT c.stay_id, le.itemid, le.valuenum,
         ROW_NUMBER() OVER (PARTITION BY c.stay_id, le.itemid
                            ORDER BY ABS(EXTRACT(EPOCH FROM (le.charttime - c.intime)))) rn
  FROM ugib3m.cut c
  JOIN mimiciv_hosp.labevents le ON le.hadm_id = c.hadm_id
  WHERE le.charttime BETWEEN c.lo AND c.hi
    AND le.valuenum IS NOT NULL
    AND le.itemid IN (51006,51222,50912,51237,51265,53189,50862,53085,50813)
)
SELECT stay_id,
  MAX(valuenum) FILTER (WHERE itemid=51006) bun,
  MAX(valuenum) FILTER (WHERE itemid=51222) hgb,
  MAX(valuenum) FILTER (WHERE itemid=50912) creatinine,
  MAX(valuenum) FILTER (WHERE itemid=51237) inr,
  MAX(valuenum) FILTER (WHERE itemid IN (51265,53189)) platelets,
  MAX(valuenum) FILTER (WHERE itemid IN (50862,53085)) albumin,
  MAX(valuenum) FILTER (WHERE itemid=50813) lactate
FROM r WHERE rn=1 GROUP BY stay_id;

-- 5. baseline vitals
CREATE TABLE ugib3m.vitals AS
SELECT c.stay_id,
  MIN(LEAST(vs.sbp, vs.sbp_ni)) AS min_sbp,
  MAX(vs.heart_rate) AS max_hr
FROM ugib3m.cut c
JOIN mimiciv_derived.vitalsign vs ON vs.stay_id = c.stay_id
WHERE vs.charttime BETWEEN c.lo AND c.hi
GROUP BY c.stay_id;

-- 6. comorbidities
CREATE TABLE ugib3m.comorb AS
SELECT b.stay_id,
  MAX(CASE WHEN d.icd_code ~ '^(5712|5715|5716|K703|K704|K74|K717|K721)' THEN 1 ELSE 0 END) cirrhosis,
  MAX(CASE WHEN d.icd_code ~ '^(428|I50|40201|40211|40291)' THEN 1 ELSE 0 END) chf,
  MAX(CASE WHEN d.icd_code ~ '^(250|E10|E11|E13)' THEN 1 ELSE 0 END) diabetes,
  MAX(CASE WHEN d.icd_code ~ '^(4560|45620|I850|I851|I864)' THEN 1 ELSE 0 END) variceal
FROM ugib3m.base b
JOIN mimiciv_hosp.diagnoses_icd d ON d.hadm_id = b.hadm_id
GROUP BY b.stay_id;

-- 7. GCS
CREATE TABLE ugib3m.gcs AS
SELECT b.stay_id, g.gcs_min AS gcs
FROM ugib3m.base b
LEFT JOIN mimiciv_derived.first_day_gcs g ON g.stay_id = b.stay_id;

-- 8. organ support, window identical to the covariate window
CREATE TABLE ugib3m.support AS
WITH v AS (
  SELECT c.stay_id,
    MAX(CASE WHEN EXISTS (
      SELECT 1 FROM mimiciv_derived.norepinephrine n
      WHERE n.stay_id=c.stay_id AND n.starttime BETWEEN c.lo AND c.hi) THEN 1
      WHEN EXISTS (
      SELECT 1 FROM mimiciv_derived.epinephrine n
      WHERE n.stay_id=c.stay_id AND n.starttime BETWEEN c.lo AND c.hi) THEN 1
      WHEN EXISTS (
      SELECT 1 FROM mimiciv_derived.vasopressin n
      WHERE n.stay_id=c.stay_id AND n.starttime BETWEEN c.lo AND c.hi) THEN 1
      WHEN EXISTS (
      SELECT 1 FROM mimiciv_derived.phenylephrine n
      WHERE n.stay_id=c.stay_id AND n.starttime BETWEEN c.lo AND c.hi) THEN 1
      WHEN EXISTS (
      SELECT 1 FROM mimiciv_derived.dopamine n
      WHERE n.stay_id=c.stay_id AND n.starttime BETWEEN c.lo AND c.hi) THEN 1
      ELSE 0 END) AS vasopressor,
    MAX(CASE WHEN EXISTS (
      SELECT 1 FROM mimiciv_derived.ventilation vt
      WHERE vt.stay_id=c.stay_id AND vt.starttime BETWEEN c.lo AND c.hi
        AND vt.ventilation_status = 'InvasiveVent') THEN 1 ELSE 0 END) AS inv_mv
  FROM ugib3m.cut c
  GROUP BY c.stay_id
)
SELECT * FROM v;

-- 9. assembled with corrected mGBS (BUN in mg/dL)
CREATE TABLE ugib3m.assembled AS
WITH s AS (
  SELECT b.*, c.egd_min, c.egd_time,
         l.bun, l.hgb, l.creatinine, l.inr, l.platelets, l.albumin, l.lactate,
         v.min_sbp, v.max_hr,
         COALESCE(co.cirrhosis,0) cirrhosis, COALESCE(co.chf,0) chf,
         COALESCE(co.diabetes,0) diabetes, COALESCE(co.variceal,0) variceal,
         g.gcs, COALESCE(su.vasopressor,0) vasopressor, COALESCE(su.inv_mv,0) inv_mv,
         CASE WHEN b.race ILIKE 'white%' THEN 'White'
              WHEN b.race ILIKE 'black%' THEN 'Black'
              WHEN b.race ILIKE 'hispanic%' OR b.race ILIKE 'south american%' THEN 'Hispanic'
              WHEN b.race ILIKE 'asian%' THEN 'Asian'
              ELSE 'Other/Unknown' END AS race5
  FROM ugib3m.base b
  JOIN ugib3m.cut c ON c.stay_id=b.stay_id
  LEFT JOIN ugib3m.labs l ON l.stay_id=b.stay_id
  LEFT JOIN ugib3m.vitals v ON v.stay_id=b.stay_id
  LEFT JOIN ugib3m.comorb co ON co.stay_id=b.stay_id
  LEFT JOIN ugib3m.gcs g ON g.stay_id=b.stay_id
  LEFT JOIN ugib3m.support su ON su.stay_id=b.stay_id
)
SELECT *,
  (CASE WHEN bun IS NULL THEN NULL WHEN bun<18.2 THEN 0 WHEN bun<22.4 THEN 2
        WHEN bun<28.0 THEN 3 WHEN bun<70.0 THEN 4 ELSE 6 END)
  + CASE WHEN hgb IS NULL THEN NULL
         WHEN s.gender='M' THEN CASE WHEN hgb>=13 THEN 0 WHEN hgb>=10 THEN 1 ELSE 2 END
         ELSE CASE WHEN hgb>=12 THEN 0 WHEN hgb>=10 THEN 1 ELSE 2 END END
  + CASE WHEN min_sbp IS NULL THEN NULL WHEN min_sbp>=110 THEN 0 WHEN min_sbp>=100 THEN 1
         WHEN min_sbp>=90 THEN 2 ELSE 3 END
  + CASE WHEN max_hr IS NULL THEN NULL WHEN max_hr>=100 THEN 1 ELSE 0 END
  + 2*cirrhosis + 2*chf AS mgbs
FROM s;

-- 10. audit
SELECT COUNT(*) total,
       COUNT(egd_min) has_egd,
       COUNT(*) FILTER (WHERE egd_min<=360) early,
       COUNT(*) FILTER (WHERE mgbs>=12) hr12,
       COUNT(*) FILTER (WHERE mgbs>=12 AND egd_min<=360) hr12_early,
       COUNT(*) FILTER (WHERE mgbs>=12 AND egd_min<=1440) hr12_24h,
       SUM(death_hosp) deaths_hosp, SUM(death_30d) deaths_30d,
       SUM(primary_dx) primary_dx_n
FROM ugib3m.assembled;

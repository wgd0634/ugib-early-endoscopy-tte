-- MIMIC UGIB endoscopy feasibility
DROP SCHEMA IF EXISTS ugib_mimic CASCADE;
CREATE SCHEMA ugib_mimic;

-- 1. UGIB admissions (ICD-9/10 codes for upper GI bleeding)
CREATE TABLE ugib_mimic.ugib_adm AS
SELECT DISTINCT d.hadm_id
FROM mimiciv_hosp.diagnoses_icd d
WHERE d.icd_code ~ '^(531|532|533|534|578|4560|4561|4562|K920|K921|K922|I8501|I8511|I982)'
   OR d.icd_code IN ('530.82','530.7','535.01','535.11','535.21','535.31','535.41','535.51','535.61','535.71','535.31');

-- 2. ICU stays for these admissions
CREATE TABLE ugib_mimic.stays AS
SELECT ie.subject_id, ie.hadm_id, ie.stay_id, ie.intime, ie.outtime,
       ROW_NUMBER() OVER (PARTITION BY ie.hadm_id ORDER BY ie.intime) AS rn
FROM mimiciv_icu.icustays ie
JOIN ugib_mimic.ugib_adm u ON u.hadm_id = ie.hadm_id;

-- 3. first endoscopy per stay (itemid 225439)
CREATE TABLE ugib_mimic.egd AS
SELECT pe.stay_id,
       MIN(pe.starttime) AS egd_time,
       EXTRACT(EPOCH FROM (MIN(pe.starttime) - s.intime))/60.0 AS egd_min
FROM mimiciv_icu.procedureevents pe
JOIN ugib_mimic.stays s ON s.stay_id = pe.stay_id
WHERE pe.itemid = 225439
GROUP BY pe.stay_id, s.intime;

-- 4. timing groups
SELECT
  COUNT(*) AS ugib_icu_stays,
  COUNT(e.egd_min) AS with_egd,
  COUNT(*) FILTER (WHERE e.egd_min BETWEEN 0 AND 360) AS lt6h,
  COUNT(*) FILTER (WHERE e.egd_min > 360 AND e.egd_min <= 1440) AS h6_24,
  COUNT(*) FILTER (WHERE e.egd_min > 1440) AS gt24,
  COUNT(*) FILTER (WHERE e.egd_min < 0) AS pre_icu
FROM ugib_mimic.stays s
LEFT JOIN ugib_mimic.egd e ON e.stay_id = s.stay_id
WHERE s.rn = 1;

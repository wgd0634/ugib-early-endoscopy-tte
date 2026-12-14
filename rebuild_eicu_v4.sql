-- ============================================================
-- eICU UGIB target trial, rebuild v4 (schema ugib4)
-- Changes vs v3:
--  (1) Haemoglobin is scored with the ORIGINAL Glasgow-Blatchford
--      weights (men 0/1/3/6, women 0/1/6). The v3 compression to a
--      maximum of 2 points had no justification: haemoglobin and sex
--      are complete in both databases.
--  (2) Endoscopy recorded before ICU admission (offset < 0) is an
--      eligibility exclusion: the patient had already received the
--      urgent strategy before time zero.
--  (3) New flags: first ICU stay of the hospitalisation (symmetry
--      with MIMIC-IV), and hospital-level endoscopy reporting volume.
--  (4) Process and secondary outcomes added.
-- ============================================================
DROP SCHEMA IF EXISTS ugib4 CASCADE;
CREATE SCHEMA ugib4;

-- hospital-level endoscopy reporting (all eICU stays, not only UGIB)
CREATE TABLE ugib4.hosp_egd AS
SELECT p.hospitalid,
       COUNT(DISTINCT t.patientunitstayid) AS hosp_egd_stays
FROM public.treatment t
JOIN public.patient p ON p.patientunitstayid = t.patientunitstayid
WHERE t.treatmentstring LIKE
      'gastrointestinal|endoscopy/gastric instrumentation|esophagogastroduodenoscopy%'
GROUP BY p.hospitalid;

-- stay-level flags
CREATE TABLE ugib4.stayflags AS
SELECT p.patientunitstayid, p.uniquepid, p.patienthealthsystemstayid,
       p.unitvisitnumber, p.hospitaladmitoffset,
       ROW_NUMBER() OVER (PARTITION BY p.patienthealthsystemstayid
                          ORDER BY p.unitvisitnumber, p.patientunitstayid) AS rn_hosp_stay,
       ROW_NUMBER() OVER (PARTITION BY p.uniquepid
                          ORDER BY p.hospitaladmitoffset, p.unitvisitnumber,
                                   p.patientunitstayid) AS rn_patient_stay
FROM public.patient p
WHERE p.patientunitstayid IN (SELECT patientunitstayid FROM ugib3.base);

-- assembled, with corrected haemoglobin scoring
CREATE TABLE ugib4.assembled AS
WITH s AS (
  SELECT a.*, f.uniquepid, f.patienthealthsystemstayid, f.rn_hosp_stay,
         f.rn_patient_stay, COALESCE(h.hosp_egd_stays,0) AS hosp_egd_stays
  FROM ugib3.assembled a
  JOIN ugib4.stayflags f ON f.patientunitstayid = a.patientunitstayid
  LEFT JOIN ugib4.hosp_egd h ON h.hospitalid = a.hospitalid
)
SELECT s.*,
  (CASE WHEN bun IS NULL THEN NULL WHEN bun<18.2 THEN 0 WHEN bun<22.4 THEN 2
        WHEN bun<28.0 THEN 3 WHEN bun<70.0 THEN 4 ELSE 6 END)
  + CASE WHEN hgb IS NULL THEN NULL
         WHEN s.gender='Male' THEN CASE WHEN hgb>=13 THEN 0 WHEN hgb>=12 THEN 1
                                        WHEN hgb>=10 THEN 3 ELSE 6 END
         ELSE CASE WHEN hgb>=12 THEN 0 WHEN hgb>=10 THEN 1 ELSE 6 END END
  + CASE WHEN min_sbp IS NULL THEN NULL WHEN min_sbp>=110 THEN 0 WHEN min_sbp>=100 THEN 1
         WHEN min_sbp>=90 THEN 2 ELSE 3 END
  + CASE WHEN max_hr IS NULL THEN NULL WHEN max_hr>=100 THEN 1 ELSE 0 END
  + 2*cirrhosis + 2*chf AS mgbs_orig_hgb
FROM s;

-- process / secondary outcomes, first 24 h after ICU admission
CREATE TABLE ugib4.outcomes AS
WITH io AS (
  SELECT b.patientunitstayid,
         SUM(io.cellvaluenumeric) AS prbc_ml_24h
  FROM ugib3.base b
  JOIN public.intakeoutput io ON io.patientunitstayid = b.patientunitstayid
  WHERE io.intakeoutputoffset BETWEEN 0 AND 1440
    AND io.cellvaluenumeric IS NOT NULL
    AND (io.celllabel ILIKE 'pRBCs%'
         OR io.celllabel ILIKE '%transfuse red blood cells%'
         OR io.celllabel ILIKE '%leukoreduced packed RBC%'
         OR io.celllabel = 'PRBC')
  GROUP BY b.patientunitstayid
), ppi AS (
  SELECT b.patientunitstayid, 1 AS ppi_24h
  FROM ugib3.base b
  JOIN public.medication m ON m.patientunitstayid = b.patientunitstayid
  WHERE m.drugstartoffset BETWEEN 0 AND 1440
    AND m.drugordercancelled = 'No'
    AND m.drugname ILIKE '%prazole%'
  GROUP BY b.patientunitstayid
), lap AS (
  SELECT b.patientunitstayid, 1 AS laparotomy
  FROM ugib3.base b
  JOIN public.treatment t ON t.patientunitstayid = b.patientunitstayid
  WHERE t.treatmentoffset BETWEEN 0 AND 43200
    AND t.treatmentstring = 'gastrointestinal|exploratory surgery|exploratory laparotomy'
  GROUP BY b.patientunitstayid
)
SELECT b.patientunitstayid,
       COALESCE(io.prbc_ml_24h,0) AS prbc_ml_24h,
       ROUND(COALESCE(io.prbc_ml_24h,0)/300.0, 2) AS prbc_units_24h,
       COALESCE(ppi.ppi_24h,0) AS ppi_24h,
       0 AS octreotide_24h,
       COALESCE(lap.laparotomy,0) AS laparotomy,
       b.unitdischargeoffset/1440.0 AS icu_los_days
FROM ugib3.base b
LEFT JOIN io  ON io.patientunitstayid  = b.patientunitstayid
LEFT JOIN ppi ON ppi.patientunitstayid = b.patientunitstayid
LEFT JOIN lap ON lap.patientunitstayid = b.patientunitstayid;

-- final wide table
CREATE TABLE ugib4.wide AS
SELECT a.patientunitstayid, a.hospitalid, a.death, a.primary_dx,
       a.first_egd,
       CASE WHEN a.first_egd IS NOT NULL AND a.first_egd<=1440 THEN 1 ELSE 0 END AS egd24,
       a.mgbs_orig_hgb AS mgbs, a.mgbs AS mgbs_v3compressed,
       a.age, a.gender, a.ethnicity, a.unittype,
       a.bun, a.hgb, a.min_sbp, a.max_hr, a.creatinine, a.inr,
       a.platelets, a.albumin, a.lactate, a.gcs,
       a.apachescore, a.predictedicumortality,
       a.vasopressor, a.inv_mv, a.cirrhosis, a.chf, a.diabetes,
       COALESCE(v.variceal,0) AS variceal,
       a.uniquepid, a.patienthealthsystemstayid,
       a.rn_hosp_stay, a.rn_patient_stay, a.hosp_egd_stays,
       a.unitdischargeoffset, a.hospitaldischargeoffset,
       o.prbc_ml_24h, o.prbc_units_24h, o.ppi_24h, o.octreotide_24h,
       o.laparotomy, o.icu_los_days
FROM ugib4.assembled a
LEFT JOIN ugib4.outcomes o ON o.patientunitstayid = a.patientunitstayid
LEFT JOIN ugib3.varices v ON v.patientunitstayid = a.patientunitstayid
WHERE a.first_egd IS NULL OR a.first_egd >= 0;   -- eligibility: no endoscopy before time zero

-- audits
SELECT COUNT(*) AS n_eligible FROM ugib4.wide;
SELECT COUNT(*) AS n_excluded_pre_icu_egd FROM ugib3.assembled WHERE first_egd < 0;
SELECT COUNT(*) FILTER (WHERE mgbs IS NOT NULL) AS mgbs_computable,
       COUNT(*) FILTER (WHERE mgbs>=12) AS ge12,
       COUNT(*) FILTER (WHERE mgbs>=10) AS ge10,
       COUNT(*) FILTER (WHERE mgbs>=14) AS ge14,
       COUNT(*) FILTER (WHERE mgbs>=12 AND first_egd<=360) AS ge12_egd6h,
       COUNT(*) FILTER (WHERE mgbs>=10 AND first_egd<=360) AS ge10_egd6h
FROM ugib4.wide;
SELECT COUNT(*) AS n_ge12, COUNT(*) FILTER (WHERE first_egd IS NOT NULL) AS with_egd,
       COUNT(*) FILTER (WHERE first_egd<=360) AS egd6h,
       COUNT(*) FILTER (WHERE first_egd<=1440) AS egd24h,
       SUM(death) AS deaths
FROM ugib4.wide WHERE mgbs>=12;
SELECT COUNT(*) AS n_ge10, COUNT(*) FILTER (WHERE first_egd IS NOT NULL) AS with_egd,
       COUNT(*) FILTER (WHERE first_egd<=360) AS egd6h,
       SUM(death) AS deaths
FROM ugib4.wide WHERE mgbs>=10;
SELECT hosp_bucket, COUNT(*) n, COUNT(*) FILTER (WHERE first_egd IS NOT NULL) egd
FROM (SELECT CASE WHEN hosp_egd_stays=0 THEN '0'
                  WHEN hosp_egd_stays<5 THEN '1-4'
                  WHEN hosp_egd_stays<20 THEN '5-19' ELSE '20+' END hosp_bucket,
             first_egd FROM ugib4.wide WHERE mgbs>=12) t
GROUP BY 1 ORDER BY 1;

\copy (SELECT * FROM ugib4.wide) TO 'eicu_wide_v4.csv' WITH (FORMAT csv, HEADER true)

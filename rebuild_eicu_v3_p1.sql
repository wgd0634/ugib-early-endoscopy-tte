-- ============================================================
-- eICU UGIB target trial, rebuild v3
-- Fixes: (1) BUN scored in mg/dL with mmol/L thresholds -> corrected
--        (2) baseline window no longer crosses time zero; window length
--            is identical for both arms (differential measurement bias)
--        (3) vasopressor now also from infusionDrug and medication
--        (4) primary-diagnosis flag added for sensitivity analysis
-- schema: ugib3
-- ============================================================
DROP SCHEMA IF EXISTS ugib3 CASCADE;
CREATE SCHEMA ugib3;

-- 1. all UGIB stays
CREATE TABLE ugib3.base AS
WITH dx AS (
  SELECT patientunitstayid,
         MAX(CASE WHEN diagnosispriority='Primary' THEN 1 ELSE 0 END) AS primary_dx
  FROM public.diagnosis
  WHERE diagnosisstring LIKE 'gastrointestinal|GI bleeding / PUD|upper GI bleeding%'
  GROUP BY patientunitstayid
)
SELECT p.patientunitstayid, p.age, p.gender, p.ethnicity, p.hospitalid,
       p.unittype, p.hospitaldischargeyear, p.unitadmitsource, p.unitadmittime24,
       p.unitdischargeoffset, p.hospitaldischargeoffset,
       p.hospitaldischargestatus,
       CASE WHEN p.hospitaldischargestatus='Expired' THEN 1 ELSE 0 END AS death,
       apr.apachescore, apr.predictedicumortality,
       COALESCE(dx.primary_dx,0) AS primary_dx
FROM dx
JOIN public.patient p ON p.patientunitstayid=dx.patientunitstayid
LEFT JOIN public.apachepatientresult apr
       ON apr.patientunitstayid=p.patientunitstayid AND apr.apacheversion='IV';

-- 2. deduped EGD events and first EGD
CREATE TABLE ugib3.egd_events AS
SELECT DISTINCT patientunitstayid, treatmentoffset AS egd_off
FROM public.treatment
WHERE treatmentstring LIKE 'gastrointestinal|endoscopy/gastric instrumentation|esophagogastroduodenoscopy%';

CREATE TABLE ugib3.egd_first AS
SELECT patientunitstayid, MIN(egd_off) AS first_egd
FROM ugib3.egd_events GROUP BY patientunitstayid;

-- 3. baseline cutoff. Lower bound -1440 min (24 h before ICU admission).
--    Upper bound is +60 min, truncated one minute before the first EGD.
--    Because the upper bound is only 60 min, the length of the window is
--    essentially identical for patients who undergo early and late endoscopy.
CREATE TABLE ugib3.cut AS
SELECT b.patientunitstayid,
       LEAST(60, COALESCE(f.first_egd-1, 60)) AS hi,
       f.first_egd
FROM ugib3.base b
LEFT JOIN ugib3.egd_first f ON f.patientunitstayid=b.patientunitstayid;

-- 4. baseline labs: value nearest to time zero inside the window
CREATE TABLE ugib3.labs AS
WITH r AS (
  SELECT c.patientunitstayid, l.labname, l.labresult,
         ROW_NUMBER() OVER (PARTITION BY c.patientunitstayid, l.labname
                            ORDER BY ABS(l.labresultoffset)) rn
  FROM ugib3.cut c
  JOIN public.lab l ON l.patientunitstayid=c.patientunitstayid
  WHERE l.labresultoffset BETWEEN -1440 AND c.hi
    AND l.labresult IS NOT NULL
    AND l.labname IN ('BUN','Hgb','creatinine','PT - INR','platelets x 1000','albumin','lactate')
)
SELECT patientunitstayid,
  MAX(labresult) FILTER (WHERE labname='BUN') bun,
  MAX(labresult) FILTER (WHERE labname='Hgb') hgb,
  MAX(labresult) FILTER (WHERE labname='creatinine') creatinine,
  MAX(labresult) FILTER (WHERE labname='PT - INR') inr,
  MAX(labresult) FILTER (WHERE labname='platelets x 1000') platelets,
  MAX(labresult) FILTER (WHERE labname='albumin') albumin,
  MAX(labresult) FILTER (WHERE labname='lactate') lactate
FROM r WHERE rn=1 GROUP BY patientunitstayid;

-- 5. baseline vitals: extremes inside the same fixed window
CREATE TABLE ugib3.vitals AS
SELECT c.patientunitstayid,
  MIN(LEAST(vp.systemicsystolic, va.noninvasivesystolic)) AS min_sbp,
  MAX(vp.heartrate) AS max_hr
FROM ugib3.cut c
LEFT JOIN public.vitalperiodic vp ON vp.patientunitstayid=c.patientunitstayid
  AND vp.observationoffset BETWEEN -1440 AND c.hi
LEFT JOIN public.vitalaperiodic va ON va.patientunitstayid=c.patientunitstayid
  AND va.observationoffset BETWEEN -1440 AND c.hi
GROUP BY c.patientunitstayid;

-- 6. comorbidities
CREATE TABLE ugib3.comorb AS
SELECT b.patientunitstayid,
  MAX(CASE WHEN ph.pasthistorypath ILIKE '%cirrhosis%' THEN 1 ELSE 0 END) cirrhosis,
  MAX(CASE WHEN ph.pasthistorypath ILIKE '%congestive heart failure%' THEN 1 ELSE 0 END) chf,
  MAX(CASE WHEN ph.pasthistorypath ILIKE '%diabetes%' THEN 1 ELSE 0 END) diabetes
FROM ugib3.base b
LEFT JOIN public.pasthistory ph ON ph.patientunitstayid=b.patientunitstayid
GROUP BY b.patientunitstayid;

-- 7. GCS
CREATE TABLE ugib3.gcs AS
SELECT b.patientunitstayid,
       COALESCE(a.eyes,0)+COALESCE(a.motor,0)+COALESCE(a.verbal,0) gcs
FROM ugib3.base b
LEFT JOIN public.apacheapsvar a ON a.patientunitstayid=b.patientunitstayid;

-- 8. pre-EGD organ support. Vasopressors are now ascertained from three
--    sources: the treatment table, the infusion drug table, and the
--    medication table.
CREATE TABLE ugib3.support AS
WITH tx AS (
  SELECT c.patientunitstayid,
    MAX(CASE WHEN t.treatmentstring LIKE 'cardiovascular|%inotropic agent%'
             OR t.treatmentstring LIKE 'cardiovascular|vasopressors%' THEN 1 ELSE 0 END) vasopressor,
    MAX(CASE WHEN t.treatmentstring LIKE 'pulmonary|ventilation and oxygenation|mechanical ventilation%'
              AND t.treatmentstring NOT ILIKE '%non-invasive%' THEN 1 ELSE 0 END) inv_mv
  FROM ugib3.cut c
  LEFT JOIN public.treatment t ON t.patientunitstayid=c.patientunitstayid
    AND t.treatmentoffset BETWEEN -1440 AND c.hi
  GROUP BY c.patientunitstayid
), inf AS (
  SELECT c.patientunitstayid, 1 AS vaso
  FROM ugib3.cut c
  JOIN public.infusiondrug i ON i.patientunitstayid=c.patientunitstayid
    AND i.infusionoffset BETWEEN -1440 AND c.hi
  WHERE i.drugname ILIKE ANY (ARRAY['%norepinephrine%','%epinephrine%','%vasopressin%',
                                    '%phenylephrine%','%dopamine%'])
  GROUP BY c.patientunitstayid
), med AS (
  SELECT c.patientunitstayid, 1 AS vaso
  FROM ugib3.cut c
  JOIN public.medication m ON m.patientunitstayid=c.patientunitstayid
    AND m.drugstartoffset BETWEEN -1440 AND c.hi
  WHERE m.drugordercancelled='No'
    AND m.drugname ILIKE ANY (ARRAY['%norepinephrine%','%levophed%','%epinephrine%',
                                    '%vasopressin%','%phenylephrine%','%dopamine%'])
  GROUP BY c.patientunitstayid
)
SELECT tx.patientunitstayid,
       GREATEST(tx.vasopressor, COALESCE(inf.vaso,0), COALESCE(med.vaso,0)) AS vasopressor,
       tx.inv_mv
FROM tx
LEFT JOIN inf ON inf.patientunitstayid=tx.patientunitstayid
LEFT JOIN med ON med.patientunitstayid=tx.patientunitstayid;

-- 9. assembled wide table with corrected mGBS
--    BUN in eICU is reported in mg/dL. The Glasgow-Blatchford BUN thresholds
--    are defined in mmol/L (6.5 / 8 / 10 / 25), so they are converted to
--    mg/dL by multiplying by 2.8: 18.2 / 22.4 / 28.0 / 70.0.
CREATE TABLE ugib3.assembled AS
WITH s AS (
  SELECT b.*, c.first_egd, l.bun, l.hgb, l.creatinine, l.inr, l.platelets, l.albumin, l.lactate,
         v.min_sbp, v.max_hr, co.cirrhosis, co.chf, co.diabetes, g.gcs,
         su.vasopressor, su.inv_mv
  FROM ugib3.base b
  JOIN ugib3.cut c ON c.patientunitstayid=b.patientunitstayid
  LEFT JOIN ugib3.labs l ON l.patientunitstayid=b.patientunitstayid
  LEFT JOIN ugib3.vitals v ON v.patientunitstayid=b.patientunitstayid
  LEFT JOIN ugib3.comorb co ON co.patientunitstayid=b.patientunitstayid
  LEFT JOIN ugib3.gcs g ON g.patientunitstayid=b.patientunitstayid
  LEFT JOIN ugib3.support su ON su.patientunitstayid=b.patientunitstayid
)
SELECT *,
  (CASE WHEN bun IS NULL THEN NULL WHEN bun<18.2 THEN 0 WHEN bun<22.4 THEN 2
        WHEN bun<28.0 THEN 3 WHEN bun<70.0 THEN 4 ELSE 6 END)
  + CASE WHEN hgb IS NULL THEN NULL
         WHEN s.gender='Male' THEN CASE WHEN hgb>=13 THEN 0 WHEN hgb>=10 THEN 1 ELSE 2 END
         ELSE CASE WHEN hgb>=12 THEN 0 WHEN hgb>=10 THEN 1 ELSE 2 END END
  + CASE WHEN min_sbp IS NULL THEN NULL WHEN min_sbp>=110 THEN 0 WHEN min_sbp>=100 THEN 1
         WHEN min_sbp>=90 THEN 2 ELSE 3 END
  + CASE WHEN max_hr IS NULL THEN NULL WHEN max_hr>=100 THEN 1 ELSE 0 END
  + 2*cirrhosis + 2*chf AS mgbs
FROM s;

-- 10. audit
SELECT COUNT(*) AS n_base FROM ugib3.assembled;
SELECT COUNT(*) FILTER (WHERE first_egd IS NOT NULL) AS with_egd,
       COUNT(*) FILTER (WHERE first_egd<=360) AS egd_6h,
       COUNT(*) FILTER (WHERE first_egd<=1440) AS egd_24h
FROM ugib3.assembled;
SELECT mgbs>=12 AS hr12, mgbs>=10 AS hr10, mgbs>=8 AS hr8, COUNT(*)
FROM ugib3.assembled GROUP BY 1,2,3 ORDER BY 1,2,3;
SELECT ROUND(AVG(vasopressor)*100,1) AS vaso_pct,
       ROUND(AVG(inv_mv)*100,1) AS mv_pct
FROM ugib3.assembled WHERE mgbs>=12;

-- ===================================================================
-- v5 rebuild of the MIMIC-IV analysis table.
--
-- Two corrections relative to rebuild_mimic_v4.sql:
--
-- 1. 30-day mortality is now measured from ICU admission (intime), the
--    same origin as the 28-day endpoint.  In v4 the 30-day endpoint was
--    inherited from the v3 base table, where it was measured from hospital
--    admission (admittime).  Because the ICU admission often follows the
--    hospital admission by several days, the 30-day count could be, and
--    was, smaller than the 28-day count (344 versus 365 in the mGBS>=12
--    cohort), which is arithmetically impossible for a longer follow-up.
--
-- 2. Exposure ascertainment for patients whose only evidence of endoscopy
--    is an ICD procedure code.  procedures_icd carries a chartdate, so the
--    date of the procedure can be compared with the ICU admission date:
--      * any chartdate earlier than the ICU admission date means the
--        endoscopy preceded time zero  -> eligibility exclusion, applied
--        symmetrically to patients who also have a minute-level timestamp;
--      * if the earliest chartdate on or after the ICU admission date
--        begins more than 6 hours after ICU admission, the endoscopy is
--        certainly later than the grace period -> comparator arm, no
--        ambiguity;
--      * if that whole calendar day ends within 6 hours of ICU admission,
--        the endoscopy is certainly within the grace period -> urgent arm;
--      * otherwise the timing is genuinely indeterminate.
--    This removes the post-baseline exclusion that was applied in v4.
-- ===================================================================

DROP SCHEMA IF EXISTS ugib5m CASCADE;
CREATE SCHEMA ugib5m;

-- ---------------------------------------------------------------- codes
CREATE TABLE ugib5m.codes AS
SELECT 9 AS v,'4513' AS c UNION ALL SELECT 9,'4413' UNION ALL SELECT 9,'4223'
UNION ALL SELECT 9,'4412' UNION ALL SELECT 9,'4411' UNION ALL SELECT 9,'4414'
UNION ALL SELECT 9,'4516'
UNION ALL SELECT 10,'0DJ00ZZ' UNION ALL SELECT 10,'0DJ03ZZ' UNION ALL SELECT 10,'0DJ04ZZ'
UNION ALL SELECT 10,'0DJ07ZZ' UNION ALL SELECT 10,'0DJ08ZZ' UNION ALL SELECT 10,'0DJ0XZZ';

CREATE TABLE ugib5m.egd_icd_dates AS
SELECT p.hadm_id, p.chartdate
FROM mimiciv_hosp.procedures_icd p
JOIN ugib5m.codes c ON c.v = p.icd_version AND c.c = p.icd_code
GROUP BY p.hadm_id, p.chartdate;

-- ---------------------------------------------------------------- wide
CREATE TABLE ugib5m.wide AS
WITH pre AS (
  SELECT w.stay_id,
         BOOL_OR(d.chartdate < w.intime::date) AS pre_icu_icd
  FROM ugib4m.wide w
  JOIN ugib5m.egd_icd_dates d ON d.hadm_id = w.hadm_id
  GROUP BY w.stay_id
), post AS (
  SELECT w.stay_id, MIN(d.chartdate) AS cd
  FROM ugib4m.wide w
  JOIN ugib5m.egd_icd_dates d ON d.hadm_id = w.hadm_id
  WHERE d.chartdate >= w.intime::date
  GROUP BY w.stay_id
)
SELECT w.*,
       (COALESCE(w.egd_min < 0, false) OR COALESCE(pre.pre_icu_icd, false))
         AS pre_icu_egd,
       post.cd AS icd_post_date,
       CASE
         WHEN w.egd_min IS NOT NULL THEN 'timestamp'
         WHEN w.egd_icd = 0 THEN 'none'
         WHEN post.cd IS NULL THEN 'pre_icu_only'
         WHEN (post.cd::timestamp - w.intime) > INTERVAL '6 hours'
              THEN 'definitely_late'
         WHEN ((post.cd::timestamp + INTERVAL '23 hours 59 minutes 59 seconds')
               - w.intime) <= INTERVAL '6 hours'
              THEN 'definitely_early'
         ELSE 'ambiguous'
       END AS icd_class,
       CASE WHEN pt.dod IS NOT NULL
                 AND pt.dod <= w.intime + INTERVAL '30 days'
            THEN 1 ELSE 0 END AS death_30d_icu
FROM ugib4m.wide w
LEFT JOIN pre  ON pre.stay_id  = w.stay_id
LEFT JOIN post ON post.stay_id = w.stay_id
LEFT JOIN mimiciv_hosp.patients pt ON pt.subject_id = w.subject_id;

-- ---------------------------------------------------------------- checks
SELECT 'mGBS>=12 total' AS what, COUNT(*) AS n
FROM ugib5m.wide WHERE mgbs >= 12
UNION ALL
SELECT 'excluded: endoscopy before ICU admission', COUNT(*)
FROM ugib5m.wide WHERE mgbs >= 12 AND pre_icu_egd
UNION ALL
SELECT 'eligible', COUNT(*)
FROM ugib5m.wide WHERE mgbs >= 12 AND NOT pre_icu_egd;

SELECT icd_class, COUNT(*) AS n, SUM(death_hosp) AS deaths_hosp
FROM ugib5m.wide WHERE mgbs >= 12 AND NOT pre_icu_egd
GROUP BY 1 ORDER BY 2 DESC;

SELECT COUNT(*) AS n_eligible,
       SUM(death_hosp) AS d_hosp,
       SUM(death_28d)  AS d_28,
       SUM(death_30d_icu) AS d_30_icu,
       SUM(death_30d)  AS d_30_old_admittime
FROM ugib5m.wide WHERE mgbs >= 12 AND NOT pre_icu_egd;

\copy (SELECT * FROM ugib5m.wide) TO 'mimic_wide_v5.csv' WITH (FORMAT csv, HEADER true)

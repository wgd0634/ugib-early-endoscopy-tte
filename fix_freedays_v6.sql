-- ===================================================================
-- v6 patch: organ-support-free days to day 28.
--
-- Bug
-- ---
-- The v4 free-day CTEs clipped each support episode to the window
-- [intime, intime + 28 days] with
--
--     LEAST(endtime, intime + 28d) - GREATEST(starttime, intime)
--
-- and then summed the result.  When an episode lies *entirely before*
-- ICU admission -- which happens in mimiciv_icu.inputevents, where
-- orders can be stamped before the ICU admission -- the clipped
-- interval is negative, so the episode subtracted from the total
-- instead of contributing nothing.  One stay accumulated -362.34 days
-- of vasopressor support.
--
-- The free-day formula then read
--
--     GREATEST(0, 28 - LEAST(28, vaso_days_28))
--
-- which clamps from below but not from above, so a negative support
-- duration became 28 - (-362.34) = 390.34 free days.  A variable that
-- is bounded on [0, 28] cannot have a standard deviation above
-- (28 - 0) / 2 = 14.0 (Popoviciu), so an SD of 18.09 was impossible
-- and identified the defect.
--
-- Fix
-- ---
-- 1. Episodes that end before ICU admission are excluded, and each
--    clipped interval is floored at zero, so no episode can subtract.
-- 2. The ICU length-of-stay component is floored at zero as well, for
--    stays whose recorded outtime precedes intime.
-- 3. All three free-day variables are clamped to [0, 28] explicitly, so
--    that the bound holds by construction whatever the upstream data.
-- ===================================================================

DROP TABLE IF EXISTS ugib4m.freedays;
CREATE TABLE ugib4m.freedays AS
WITH vent AS (
  SELECT b.stay_id,
         SUM(GREATEST(0, EXTRACT(EPOCH FROM (
                LEAST(COALESCE(v.endtime, b.intime + INTERVAL '28 days'),
                      b.intime + INTERVAL '28 days')
              - GREATEST(v.starttime, b.intime)))/86400.0)) AS vent_days
  FROM ugib3m.base b
  JOIN mimiciv_derived.ventilation v ON v.stay_id = b.stay_id
  WHERE v.ventilation_status = 'InvasiveVent'
    AND COALESCE(v.endtime, b.intime + INTERVAL '28 days') > b.intime
    AND v.starttime < b.intime + INTERVAL '28 days'
  GROUP BY b.stay_id
), vaso AS (
  SELECT b.stay_id,
         SUM(GREATEST(0, EXTRACT(EPOCH FROM (
                LEAST(i.endtime, b.intime + INTERVAL '28 days')
              - GREATEST(i.starttime, b.intime)))/86400.0)) AS vaso_days
  FROM ugib3m.base b
  JOIN mimiciv_icu.inputevents i ON i.stay_id = b.stay_id
  WHERE i.itemid IN (221906,221289,221749,222315,221662,229630,229632,229617)
    AND i.endtime IS NOT NULL AND i.endtime > i.starttime
    AND i.endtime > b.intime
    AND i.starttime < b.intime + INTERVAL '28 days'
  GROUP BY b.stay_id
)
SELECT b.stay_id,
       GREATEST(0, EXTRACT(EPOCH FROM (
                LEAST(b.outtime, b.intime + INTERVAL '28 days')
              - b.intime))/86400.0) AS icu_days_28,
       COALESCE(vent.vent_days, 0) AS vent_days_28,
       COALESCE(vaso.vaso_days, 0) AS vaso_days_28
FROM ugib3m.base b
LEFT JOIN vent ON vent.stay_id = b.stay_id
LEFT JOIN vaso ON vaso.stay_id = b.stay_id;

-- Recompute the three free-day columns in the v4 wide table, with a hard
-- clamp to [0, 28].
UPDATE ugib4m.wide w SET
  icu_free_days_28 = CASE WHEN w.death_28d = 1 THEN 0
    ELSE LEAST(28, GREATEST(0, 28 - LEAST(28, COALESCE(f.icu_days_28, 0)))) END,
  vent_free_days_28 = CASE WHEN w.death_28d = 1 THEN 0
    ELSE LEAST(28, GREATEST(0, 28 - LEAST(28, COALESCE(f.vent_days_28, 0)))) END,
  vaso_free_days_28 = CASE WHEN w.death_28d = 1 THEN 0
    ELSE LEAST(28, GREATEST(0, 28 - LEAST(28, COALESCE(f.vaso_days_28, 0)))) END
FROM ugib4m.freedays f
WHERE f.stay_id = w.stay_id;

-- ---------------------------------------------------------------- audit
SELECT 'vaso_days_28' AS v, MIN(vaso_days_28) AS lo, MAX(vaso_days_28) AS hi,
       COUNT(*) FILTER (WHERE vaso_days_28 < 0) AS n_neg
FROM ugib4m.freedays
UNION ALL
SELECT 'vent_days_28', MIN(vent_days_28), MAX(vent_days_28),
       COUNT(*) FILTER (WHERE vent_days_28 < 0) FROM ugib4m.freedays
UNION ALL
SELECT 'icu_days_28', MIN(icu_days_28), MAX(icu_days_28),
       COUNT(*) FILTER (WHERE icu_days_28 < 0) FROM ugib4m.freedays;

SELECT 'icu_free_days_28' AS v, MIN(icu_free_days_28) AS lo,
       MAX(icu_free_days_28) AS hi,
       COUNT(*) FILTER (WHERE icu_free_days_28 < 0 OR icu_free_days_28 > 28)
       AS n_out, ROUND(STDDEV_SAMP(icu_free_days_28)::numeric, 3) AS sd
FROM ugib4m.wide
UNION ALL
SELECT 'vent_free_days_28', MIN(vent_free_days_28), MAX(vent_free_days_28),
       COUNT(*) FILTER (WHERE vent_free_days_28 < 0 OR vent_free_days_28 > 28),
       ROUND(STDDEV_SAMP(vent_free_days_28)::numeric, 3) FROM ugib4m.wide
UNION ALL
SELECT 'vaso_free_days_28', MIN(vaso_free_days_28), MAX(vaso_free_days_28),
       COUNT(*) FILTER (WHERE vaso_free_days_28 < 0 OR vaso_free_days_28 > 28),
       ROUND(STDDEV_SAMP(vaso_free_days_28)::numeric, 3) FROM ugib4m.wide;

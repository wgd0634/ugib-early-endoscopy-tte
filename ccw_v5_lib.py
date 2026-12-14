# -*- coding: utf-8 -*-
"""Shared library for the v5 clone-censor-weight analyses.

Fixes relative to ccw_v4_lib.py
-------------------------------
1. load_mimic reads the v5 table, in which the 30-day endpoint is measured
   from ICU admission rather than from hospital admission, so that the
   30-day count can no longer be smaller than the 28-day count.
2. apply_exposure_rule no longer excludes patients whose only evidence of
   endoscopy is an ICD procedure code.  Excluding them used a
   post-baseline event to define eligibility.  The v5 table classifies
   them from the chartdate of the procedure: those certainly outside the
   grace period join the comparator arm, those certainly inside it join the
   urgent arm, and only the genuinely indeterminate remain unresolved.
   Patients with an endoscopy dated before ICU admission are removed as a
   time-zero eligibility failure, as in eICU.
"""
import warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.optimize import minimize
from sklearn.linear_model import LogisticRegression
from sklearn.experimental import enable_iterative_imputer  # noqa: F401
from sklearn.impute import IterativeImputer

D = os.path.dirname(os.path.abspath(__file__))
GRACE = 360
DAY28 = 1440 * 28

EICU_CONT = ["age_num", "bun", "hgb", "min_sbp", "max_hr", "creatinine", "inr",
             "platelets", "albumin", "lactate", "gcs", "apachescore",
             "vasopressor", "inv_mv", "cirrhosis", "chf", "diabetes", "variceal"]
EICU_CATS = ["gender", "eth5", "unittype"]
MIMIC_CONT = ["age", "bun", "hgb", "min_sbp", "max_hr", "creatinine", "inr",
              "platelets", "albumin", "lactate", "gcs",
              "vasopressor", "inv_mv", "cirrhosis", "chf", "diabetes", "variceal"]
MIMIC_CATS = ["gender", "race5"]
HIGH_MISS = ["albumin", "lactate", "inr"]

# Prespecified reduced covariate sets.  The full design matrix contains
# about thirty columns, which is not supportable when the urgent arm
# holds few uncensored observations.
IPCW_EICU = ["age_num", "bun", "hgb", "min_sbp", "max_hr", "creatinine", "inr",
             "gcs", "apachescore", "cirrhosis", "chf", "variceal",
             "vasopressor", "inv_mv", "miss_inr"]
IPCW_MIMIC = ["age", "bun", "hgb", "min_sbp", "max_hr", "creatinine", "inr",
              "gcs", "cirrhosis", "chf", "variceal", "vasopressor", "inv_mv",
              "miss_inr"]
BAL_EICU = ["age_num", "bun", "hgb", "min_sbp", "max_hr", "cirrhosis", "chf",
            "variceal", "vasopressor", "inv_mv", "gcs", "apachescore"]
BAL_MIMIC = ["age", "bun", "hgb", "min_sbp", "max_hr", "cirrhosis", "chf",
             "variceal", "vasopressor", "inv_mv", "gcs"]

# ---------------------------------------------------------------- primary set
# Prespecified primary balancing set, used with entropy balancing.
#
# The v4 reduced IPCW set omitted the albumin/lactate missingness
# indicators.  Those indicators are the strongest measured predictors of
# treatment assignment in MIMIC-IV (unweighted SMD 0.556 for "lactate not
# measured"), because whether a lactate or albumin was drawn at all is a
# marker of resuscitation and monitoring intensity.  Leaving them out of the
# weighting model left a post-weighting SMD of 0.255 (eICU) and 0.601
# (MIMIC-IV) -- worse than no weighting at all.
#
# The primary set therefore balances the clinical core, the three
# high-missingness laboratory values *and* their missingness indicators, the
# remaining laboratory covariates, and race/ethnicity.  Entropy balancing
# (rather than inverse probability weighting) is used for the primary
# analysis because it targets covariate balance directly: with only 84
# uncensored urgent-arm observations in MIMIC-IV, L2-penalised logistic
# IPCW could not bring the maximum absolute SMD below about 0.21.
MISS3 = ["miss_albumin", "miss_lactate", "miss_inr"]
LABS2 = ["albumin", "lactate"]
PRIMARY_EICU = (["age_num", "bun", "hgb", "min_sbp", "max_hr", "creatinine",
                 "inr", "gcs", "apachescore", "cirrhosis", "chf", "variceal",
                 "vasopressor", "inv_mv"]
                + MISS3 + LABS2 + ["platelets", "diabetes"]
                + ["eth5_Black", "eth5_Hispanic", "eth5_Other/Unknown",
                   "eth5_White", "gender_Male"]
                + ["unittype_MICU", "unittype_Med-Surg ICU",
                   "unittype_Neuro ICU", "unittype_SICU"])
PRIMARY_MIMIC = (["age", "bun", "hgb", "min_sbp", "max_hr", "creatinine",
                  "inr", "gcs", "cirrhosis", "chf", "variceal",
                  "vasopressor", "inv_mv"]
                 + MISS3 + LABS2 + ["platelets", "diabetes"]
                 + ["race5_Black", "race5_Hispanic", "race5_Other/Unknown",
                    "race5_White", "gender_M"])


# ------------------------------------------------------------------ loaders
def load_eicu():
    d = pd.read_csv(D + r"\eicu_wide_v4.csv")
    d["age_num"] = d["age"].astype(str).str.replace("> 89", "90", regex=False)
    d["age_num"] = pd.to_numeric(d["age_num"], errors="coerce")

    def eth5(v):
        v = str(v)
        return {"Caucasian": "White", "African American": "Black",
                "Hispanic": "Hispanic", "Asian": "Asian"}.get(v, "Other/Unknown")

    d["eth5"] = d["ethnicity"].map(eth5)
    d["unittype"] = d["unittype"].replace({
        "Cardiac ICU": "Cardiac/Cardiothoracic ICU",
        "CSICU": "Cardiac/Cardiothoracic ICU",
        "CTICU": "Cardiac/Cardiothoracic ICU",
        "CCU-CTICU": "Cardiac/Cardiothoracic ICU"})
    d["id"] = d["patientunitstayid"]
    d["egd_min"] = d["first_egd"]
    d["outcome_hosp"] = d["death"]
    d["outcome_30d"] = np.nan
    d["followup_min"] = d["hospitaldischargeoffset"]
    d["cluster"] = d["hospitalid"]
    return d


def load_mimic():
    d = pd.read_csv(D + r"\mimic_wide_v5.csv")
    d["id"] = d["stay_id"]
    d["outcome_hosp"] = d["death_hosp"]
    # Both the 28-day and the 30-day endpoint are measured from ICU
    # admission.  In v4 the 30-day endpoint came from the v3 base table,
    # where it was measured from hospital admission; because the ICU
    # admission often follows the hospital admission by several days, the
    # 30-day count could be smaller than the 28-day count.
    d["outcome_30d"] = d["death_30d_icu"]
    d["outcome_28d"] = d["death_28d"]
    d["followup_min"] = d["followup_min"]
    d["cluster"] = d["stay_id"]
    # PostgreSQL COPY writes booleans as t/f, which pandas reads as strings.
    d["pre_icu_egd"] = d["pre_icu_egd"].map(
        lambda v: str(v).strip().lower() in ("t", "true", "1", "yes"))
    return d


def apply_exposure_rule(wide, ambiguous="standard"):
    """Assign a strategy to patients whose only evidence of endoscopy is an
    ICD procedure code.

    The v5 table carries ``icd_class`` and ``pre_icu_egd``.

    Patients with any endoscopy record dated before the ICU admission are
    removed first.  For them the ICU admission is not the start of the
    bleeding episode, so time zero is misspecified; this is the same
    eligibility rule already applied in eICU, where patients with a
    negative endoscopy offset were excluded.

    The remaining ICD-only patients are classified from the chartdate of
    their earliest endoscopy on or after the day of ICU admission:

    ``definitely_late``   the calendar day of the procedure begins more than
                          six hours after ICU admission, so the endoscopy
                          certainly fell outside the grace period.  The
                          comparator clone adheres and the urgent clone is
                          censored at the end of the grace period.
    ``definitely_early``  the whole calendar day lies within six hours of
                          ICU admission, so the endoscopy certainly fell
                          inside the grace period.  The timing is set to the
                          median observed time of early endoscopy in the
                          same database.
    ``ambiguous``         indeterminate.  ``standard`` (primary) treats them
                          as having had no endoscopy within the grace
                          period; ``urgent`` sets the timing to the median
                          early time; ``exclude`` drops them.  The two
                          extremes are reported as sensitivity analyses.
    """
    w = wide.copy()
    if "icd_class" not in w.columns:
        return w

    w = w[~w["pre_icu_egd"].map(
        lambda v: str(v).strip().lower() in ("t", "true", "1", "yes"))].copy()

    early = w.loc[(w["egd_min"] >= 0) & (w["egd_min"] <= GRACE), "egd_min"]
    med = float(early.median()) if len(early) else 180.0

    m_early = w["icd_class"] == "definitely_early"
    w.loc[m_early, "egd_min"] = med

    m_amb = w["icd_class"] == "ambiguous"
    if ambiguous == "standard":
        pass
    elif ambiguous == "urgent":
        w.loc[m_amb, "egd_min"] = med
    elif ambiguous == "exclude":
        w = w[~m_amb].copy()
    else:
        raise ValueError(ambiguous)
    return w


# ------------------------------------------------------------------ CCW
def build_ccw(wide, variant="strategy", outcome="outcome_hosp", grace=GRACE,
              continuous=False, death_col="outcome_hosp",
              legacy_grace_death=False):
    """One row per (patient, arm).

    A clone is censored when it deviates from its assigned strategy.
    Death is an event only if it occurs at or before the deviation time;
    deaths that follow a deviation are not attributed to that arm.

    ``legacy_grace_death=True`` reproduces the v3 behaviour, in which every
    death inside the grace period was attributed to both arms regardless of
    whether the clone had already deviated.  It is kept only to quantify the
    impact of the correction.
    """
    w = wide.copy()
    egd = pd.to_numeric(w["egd_min"], errors="coerce").values.astype(float)
    fu = pd.to_numeric(w["followup_min"], errors="coerce").values.astype(float)
    out = pd.to_numeric(w[outcome], errors="coerce").values
    dout = pd.to_numeric(w[death_col], errors="coerce").values
    death_t = np.where(dout == 1, fu, np.inf)

    # Administrative horizon of the outcome.  A death that occurs after the
    # horizon of a fixed-time endpoint (28 or 30 days) is not an event for
    # that endpoint, even though the clone never deviated from its strategy.
    # Without this, every in-hospital death was counted as an event in the
    # comparator arm of the 28-day and 30-day analyses, which made the number
    # of events in that arm exceed the number of deaths in the whole cohort.
    horizon = {"outcome_28d": 28 * 1440.0,
               "outcome_30d": 30 * 1440.0}.get(outcome, np.inf)
    in_horizon = death_t <= horizon

    got = (~np.isnan(egd)) & (egd >= 0) & (egd <= grace)

    # ---------------- urgent arm: deviation if no endoscopy by `grace`
    u = w.copy()
    u["arm"] = "urgent"
    dev_u = np.where(got, np.inf, float(grace))
    u_ev = (death_t <= dev_u) & np.isfinite(death_t) & in_horizon
    u["censored"] = np.where(u_ev | got, 0, 1)
    u["event"] = np.where(u_ev, 1, np.where(got, np.nan_to_num(out), 0))
    u["t_end"] = np.where(u_ev, death_t, np.where(got, fu, float(grace)))
    u["y"] = np.where(u["censored"] == 1, np.nan,
                      out if continuous else u["event"].values)

    # ---------------- standard arm
    s = w.copy()
    s["arm"] = "standard"
    if variant == "strict":
        adheres = (~np.isnan(egd)) & (egd > grace) & (egd <= 1440)
        dev_s = np.where(got, egd, np.where(adheres, np.inf, 1440.0))
    else:
        adheres = ~got
        dev_s = np.where(got, egd, np.inf)
    s_ev = (death_t <= dev_s) & np.isfinite(death_t) & in_horizon
    s["censored"] = np.where(s_ev | adheres, 0, 1)
    s["event"] = np.where(s_ev, 1, np.where(adheres, np.nan_to_num(out), 0))
    s["t_end"] = np.where(s_ev, death_t, np.where(adheres, fu, dev_s))
    s["y"] = np.where(s["censored"] == 1, np.nan,
                      out if continuous else s["event"].values)

    if legacy_grace_death:
        died_early = (death_t <= grace) & np.isfinite(death_t) & in_horizon
        u["censored"] = np.where(died_early | got, 0, 1)
        u["event"] = np.where(died_early, 1, np.where(got, np.nan_to_num(out), 0))
        u["t_end"] = np.where(died_early, death_t,
                              np.where(got, fu, float(grace)))
        u["y"] = np.where(u["censored"] == 1, np.nan,
                          out if continuous else u["event"].values)
        s["censored"] = np.where(died_early, 0, np.where(got, 1, 0))
        s["event"] = np.where(died_early, 1,
                              np.where(got, 0, np.nan_to_num(out)))
        s["t_end"] = np.where(died_early, death_t, np.where(got, egd, fu))
        s["y"] = np.where(s["censored"] == 1, np.nan,
                          out if continuous else s["event"].values)

    return pd.concat([u, s], ignore_index=True)


# ------------------------------------------------------------------ design
def make_design(d, cont, cats, impute="median", add_indicators=True,
                drop_high_missing=False, seed=0):
    w = d.copy()
    use_cont = [c for c in cont if not (drop_high_missing and c in HIGH_MISS)]
    if add_indicators:
        for c in HIGH_MISS:
            if c in w.columns:
                w["miss_" + c] = w[c].isna().astype(float)
    if impute == "median":
        for c in use_cont:
            w[c] = pd.to_numeric(w[c], errors="coerce")
            w[c] = w[c].fillna(w[c].median())
    elif impute == "mice":
        imp = IterativeImputer(sample_posterior=True, random_state=seed,
                               max_iter=10)
        cols = [c for c in use_cont if c in w.columns]
        w[cols] = imp.fit_transform(w[cols].apply(pd.to_numeric, errors="coerce"))
    else:
        raise ValueError(impute)
    for c in cats:
        w[c] = w[c].fillna(w[c].mode()[0])
    Xn = w[use_cont].astype(float)
    Xn = (Xn - Xn.mean()) / Xn.std(ddof=0).replace(0, 1)
    parts = [Xn]
    if add_indicators:
        parts.append(w[["miss_" + c for c in HIGH_MISS if "miss_" + c in w.columns]])
    Xc = pd.get_dummies(w[cats], drop_first=True, dtype=float)
    parts.append(Xc)
    return w, pd.concat(parts, axis=1)


# ------------------------------------------------------------------ weights
def ipcw_weights(X, comp, C=1.0):
    marg = comp.mean()
    clf = LogisticRegression(penalty="l2", C=C, max_iter=2000)
    clf.fit(X.values, comp)
    p = np.clip(clf.predict_proba(X.values)[:, 1], 1e-6, 1 - 1e-6)
    return np.where(comp == 1, marg / p, 0.0)


def entropy_weights(X, comp, tol=1e-8):
    target = X.values.mean(axis=0)
    Xs = X.values[comp == 1] - target
    n = Xs.shape[0]

    def obj(lam):
        z = np.clip(Xs @ lam, -50, 50)
        m = z.max()
        lse = m + np.log(np.mean(np.exp(z - m)))
        return lse, (np.exp(z - lse) @ Xs) / n

    res = minimize(obj, np.zeros(Xs.shape[1]), jac=True, method="L-BFGS-B",
                   options={"maxiter": 500, "ftol": tol})
    z = np.clip(Xs @ res.x, -50, 50)
    wt = np.exp(z - z.max())
    wt = wt / wt.sum() * n
    out = np.zeros(len(comp))
    out[comp == 1] = wt
    return out


# ------------------------------------------------------------------ effects
def effects(long, cont, cats, method="ipcw", impute="median",
            add_indicators=True, drop_high_missing=False, truncate=None,
            seed=0, return_weights=False, entropy_cols=None, ipcw_cols=None,
            continuous=False):
    w, X = make_design(long, cont, cats, impute=impute,
                       add_indicators=add_indicators,
                       drop_high_missing=drop_high_missing, seed=seed)
    risks, wmax, wstore = {}, {}, {}
    for arm in ["urgent", "standard"]:
        idx = w.arm.values == arm
        comp = 1 - w.censored.values[idx]
        if comp.sum() < 5:
            return None
        if method in ("ipcw", "aipw"):
            cols = ipcw_cols if ipcw_cols else list(X.columns)
            cols = [c for c in cols if c in X.columns]
            wt = ipcw_weights(X.loc[idx, cols], comp)
        elif method == "entropy":
            cols = entropy_cols if entropy_cols else list(X.columns)
            cols = [c for c in cols if c in X.columns]
            wt = entropy_weights(X.loc[idx, cols], comp)
        else:
            raise ValueError(method)
        if truncate is not None and (wt > 0).sum() > 0:
            cap = np.quantile(wt[wt > 0], truncate)
            wt = np.minimum(wt, cap)
        wstore[arm] = (idx, wt)
        wmax[arm] = float(wt.max())
        yy = w.y.values[idx]
        ok = (wt > 0) & np.isfinite(yy)
        risks[arm] = np.average(yy[ok], weights=wt[ok]) if ok.sum() else np.nan

    if method == "aipw":
        # IPCW-weighted outcome regression, standardised over the whole
        # population at time zero (doubly robust).
        unc = w.censored.values == 0
        wtv = np.zeros(len(w))
        for arm in ["urgent", "standard"]:
            idx, wt = wstore[arm]
            wtv[idx] = wt
        a = (w.arm.values == "urgent").astype(float)
        Xd = np.column_stack([a, X.values])
        ok = unc & np.isfinite(w.y.values)
        try:
            fit = sm.GLM(w.y.values[ok], Xd[ok], family=sm.families.Binomial(),
                         freq_weights=wtv[ok]).fit()
            p1 = fit.predict(np.column_stack([np.ones(len(w)), X.values]))
            p0 = fit.predict(np.column_stack([np.zeros(len(w)), X.values]))
            risks["urgent"] = float(np.mean(p1))
            risks["standard"] = float(np.mean(p0))
        except Exception:
            return None

    r1, r0 = risks["urgent"], risks["standard"]
    if not np.isfinite(r1) or not np.isfinite(r0):
        return None
    res = {"RD": r1 - r0, "risk_urgent": r1, "risk_standard": r0,
           "wmax_urgent": wmax["urgent"], "wmax_standard": wmax["standard"]}
    if not continuous:
        if r1 <= 0 or r0 <= 0:
            return None
        res["RR_log"] = np.log(r1 / r0)
    if return_weights:
        res["weights"] = wstore
        res["design"] = (w, X)
    return res


def bootstrap(long, cont, cats, cluster_col, B=1000, seed=20261205,
              continuous=False, **kw):
    """Cluster bootstrap with multiplicity preserved."""
    rng = np.random.default_rng(seed)
    ids = long[cluster_col].unique()
    groups = long.groupby(cluster_col).indices
    n = len(ids)
    out = []
    for _ in range(B):
        samp = rng.choice(ids, size=n, replace=True)
        rows = np.concatenate([groups[c] for c in samp])
        d = long.iloc[rows]
        try:
            e = effects(d, cont, cats, continuous=continuous, **kw)
        except Exception:
            e = None
        if e is not None:
            rec = {"RD": e["RD"]}
            if not continuous:
                rec["RR_log"] = e["RR_log"]
            out.append(rec)
    return pd.DataFrame(out)


def summarise(est, boot, label, continuous=False):
    rd_lo, rd_hi = np.quantile(boot["RD"], [0.025, 0.975])
    r = {"analysis": label,
         "risk_urgent": round(est["risk_urgent"], 4),
         "risk_standard": round(est["risk_standard"], 4),
         "RD": round(est["RD"], 4),
         "RD_lo": round(rd_lo, 4), "RD_hi": round(rd_hi, 4),
         "wmax_urgent": round(est["wmax_urgent"], 2),
         "wmax_standard": round(est["wmax_standard"], 2),
         "n_boot": len(boot)}
    if continuous:
        r["RR"] = r["RR_lo"] = r["RR_hi"] = np.nan
    else:
        lo, hi = np.exp(np.quantile(boot["RR_log"], [0.025, 0.975]))
        r["RR"] = round(np.exp(est["RR_log"]), 4)
        r["RR_lo"] = round(lo, 4)
        r["RR_hi"] = round(hi, 4)
    return r


def rubin_pool(ests, boots, continuous=False, m=None):
    """Pool m imputed datasets with Rubin's rules."""
    m = m or len(ests)
    key = "RD" if continuous else "RR_log"
    q = float(np.mean([e[key] for e in ests]))
    W = float(np.mean([np.var(b[key].values, ddof=1) for b in boots]))
    Bv = float(np.var([e[key] for e in ests], ddof=1)) if m > 1 else 0.0
    T = W + (1 + 1 / m) * Bv
    se = np.sqrt(T)
    res = {"est": q, "se": se, "lo": q - 1.96 * se, "hi": q + 1.96 * se,
           "W": W, "B": Bv, "T": T}
    if not continuous:
        res["RR"] = float(np.exp(q))
        res["RR_lo"] = float(np.exp(q - 1.96 * se))
        res["RR_hi"] = float(np.exp(q + 1.96 * se))
    return res


def e_value(rr):
    if rr is None or not np.isfinite(rr) or rr <= 0:
        return np.nan
    r = rr if rr >= 1 else 1 / rr
    return r + np.sqrt(r * (r - 1))


def e_value_ci(rr, lo, hi):
    """E-value for the point estimate and for the CI limit nearest the null."""
    if not np.isfinite(lo) or not np.isfinite(hi):
        return np.nan, np.nan
    if lo <= 1 <= hi:
        return e_value(rr), 1.0
    return e_value(rr), e_value(lo if lo > 1 else hi)


def e_value_to_explain(observed_rr, target_rr):
    """Strength of unmeasured confounding needed to move the observed
    estimate to a hypothesised true effect (e.g. 0.75)."""
    return e_value(observed_rr / target_rr)


# ---------------------------------------------------------------- balance
def weighted_smd(long, cont, cats, cols, method="entropy",
                 add_indicators=True, drop_high_missing=False, truncate=None):
    """Post-weighting standardised mean differences, plus ESS per arm.

    The SMD is reported for *every* column of the design matrix, not only
    for the columns that entered the weighting model, so that residual
    imbalance on variables left out of the model is visible.
    """
    w, X = make_design(long, cont, cats, add_indicators=add_indicators,
                       drop_high_missing=drop_high_missing)
    arms = {}
    for arm in ["urgent", "standard"]:
        idx = w.arm.values == arm
        comp = 1 - w.censored.values[idx]
        use = [c for c in cols if c in X.columns]
        if method == "entropy":
            wt = entropy_weights(X.loc[idx, use], comp)
        else:
            wt = ipcw_weights(X.loc[idx, use], comp)
        if truncate is not None and (wt > 0).sum():
            wt = np.minimum(wt, np.quantile(wt[wt > 0], truncate))
        arms[arm] = (X.loc[idx], wt, comp)

    Xa, wa, ca = arms["urgent"]
    Xb, wb, cb = arms["standard"]
    rows = []
    for c in X.columns:
        xa, xb = Xa[c].values[ca == 1], Xb[c].values[cb == 1]
        w1, w2 = wa[ca == 1], wb[cb == 1]
        m1, m2 = np.average(xa, weights=w1), np.average(xb, weights=w2)
        v1 = np.average((xa - m1) ** 2, weights=w1)
        v2 = np.average((xb - m2) ** 2, weights=w2)
        sd = np.sqrt((v1 + v2) / 2)
        # unweighted, on the same uncensored observations
        ua, ub = Xa[c].values[ca == 1], Xb[c].values[cb == 1]
        usd = np.sqrt((ua.var(ddof=1) + ub.var(ddof=1)) / 2)
        rows.append({"covariate": c,
                     "smd_unweighted": 0.0 if usd == 0 else (ua.mean() - ub.mean()) / usd,
                     "smd_weighted": 0.0 if sd == 0 else (m1 - m2) / sd,
                     "in_model": int(c in cols)})
    ess = {}
    for arm, (Xa, wt, comp) in arms.items():
        ww = wt[comp == 1]
        ess[arm] = float((ww.sum() ** 2) / (ww ** 2).sum()) if len(ww) else 0.0
    return pd.DataFrame(rows), ess


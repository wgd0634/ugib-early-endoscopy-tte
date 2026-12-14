# -*- coding: utf-8 -*-
"""Naive (immortal-time-biased) analysis with bootstrap CIs, two-database
meta-analysis, and E-values for the v5 cohorts.

The meta-analysis is now produced for the primary estimator *and* for each
prespecified alternative estimator, so that the reader can see whether the
pooled result depends on the choice of weighting method.
"""
import warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.linear_model import LogisticRegression
import ccw_v5_lib as L

D = L.D
THR = 12
B = 1000

SPECS = {
    "eICU": dict(loader=L.load_eicu, cont=L.EICU_CONT, cats=L.EICU_CATS,
                 clus="hospitalid", ipcw=L.IPCW_EICU, prim=L.PRIMARY_EICU),
    "MIMIC": dict(loader=L.load_mimic, cont=L.MIMIC_CONT, cats=L.MIMIC_CATS,
                  clus="stay_id", ipcw=L.IPCW_MIMIC, prim=L.PRIMARY_MIMIC),
}


def naive_ps(d, cont, cats, clus, B=B, seed=20261205):
    """IPTW on the 24 h endoscopy cohort, with a cluster bootstrap."""
    rng = np.random.default_rng(seed)
    ids = d[clus].unique()
    groups = d.groupby(clus).indices

    def one(x):
        w, X = L.make_design(x, cont, cats)
        a = (x.egd_min.values <= 360).astype(int)
        y = x.outcome_hosp.values.astype(float)
        if a.sum() < 5 or (1 - a).sum() < 5:
            return None
        clf = LogisticRegression(penalty="l2", C=1.0, max_iter=2000)
        clf.fit(X.values, a)
        p = np.clip(clf.predict_proba(X.values)[:, 1], 1e-6, 1 - 1e-6)
        wgt = np.where(a == 1, 1 / p, 1 / (1 - p))
        r1 = np.average(y[a == 1], weights=wgt[a == 1])
        r0 = np.average(y[a == 0], weights=wgt[a == 0])
        if r1 <= 0 or r0 <= 0:
            return None
        return {"ps": np.log(r1 / r0),
                "crude": np.log(y[a == 1].mean() / y[a == 0].mean())}

    est = one(d)
    boots = []
    for _ in range(B):
        samp = rng.choice(ids, size=len(ids), replace=True)
        rows = np.concatenate([groups[c] for c in samp])
        try:
            e = one(d.iloc[rows])
        except Exception:
            e = None
        if e is not None:
            boots.append(e)
    bt = pd.DataFrame(boots)
    out = {"n_urgent": int((d.egd_min.values <= 360).sum()),
           "n_standard": int((d.egd_min.values > 360).sum()),
           "deaths_urgent": int(d.outcome_hosp.values[d.egd_min.values <= 360].sum()),
           "deaths_standard": int(d.outcome_hosp.values[d.egd_min.values > 360].sum())}
    out["crude_RR"] = round(np.exp(est["crude"]), 4)
    out["crude_lo"] = round(np.exp(np.quantile(bt["crude"], .025)), 4)
    out["crude_hi"] = round(np.exp(np.quantile(bt["crude"], .975)), 4)
    out["ps_RR"] = round(np.exp(est["ps"]), 4)
    out["ps_lo"] = round(np.exp(np.quantile(bt["ps"], .025)), 4)
    out["ps_hi"] = round(np.exp(np.quantile(bt["ps"], .975)), 4)
    out["n_boot"] = len(bt)
    return out


# ------------------------------------------------------------------ naive
# The naive analysis reproduces what a conventional analysis would do: it
# conditions on the *observed* endoscopy time and therefore keeps only
# patients whose endoscopy time is known to the minute.
naive_rows = []
for db, sp in SPECS.items():
    d = sp["loader"]()
    sub = d[d.mgbs.notna() & (d.mgbs >= THR)]
    sub = L.apply_exposure_rule(sub, ambiguous="standard")
    if "icd_class" in sub.columns:
        sub = sub[sub.icd_class == "timestamp"].copy()
    sub = sub[(sub.egd_min >= 0) & (sub.egd_min <= 1440)].copy()
    r = naive_ps(sub, sp["cont"], sp["cats"], sp["clus"])
    r["db"] = db
    # the eligible high-risk cohort after the pre-ICU endoscopy exclusion,
    # which is the denominator the naive analysis is compared against
    elig = L.apply_exposure_rule(d[d.mgbs.notna() & (d.mgbs >= THR)],
                                 ambiguous="standard")
    r["n_cohort"] = len(elig)
    naive_rows.append(r)
    print(db, "naive:", r, flush=True)
pd.DataFrame(naive_rows).to_csv(D + r"\幼稚分析对照_v5.csv", index=False,
                                encoding="utf-8-sig")

# ------------------------------------------------------------------ meta
prim = pd.read_csv(D + r"\CCW主分析_v5.csv")


def pick(df, **kw):
    m = df.copy()
    for k, v in kw.items():
        m = m[m[k] == v]
    return m


def pool(label, sel):
    ys, ses = [], []
    for db, oc, meth in sel:
        q = pick(prim, db=db, thr=THR, variant="strategy", outcome=oc,
                 method=meth, ambiguous="standard")
        if not len(q):
            continue
        q = q.iloc[0]
        ys.append(np.log(q.RR))
        ses.append((np.log(q.RR_hi) - np.log(q.RR_lo)) / (2 * 1.96))
    if len(ys) < 2:
        return None
    ys, ses = np.array(ys), np.array(ses)
    wfe = 1 / ses ** 2
    fe = (wfe * ys).sum() / wfe.sum()
    fe_se = np.sqrt(1 / wfe.sum())
    Q = (wfe * (ys - fe) ** 2).sum()
    k = len(ys)
    pQ = 1 - stats.chi2.cdf(Q, k - 1)
    I2 = max(0.0, (Q - (k - 1)) / Q * 100) if Q > 0 else 0.0
    c = wfe.sum() - (wfe ** 2).sum() / wfe.sum()
    tau2 = max(0.0, (Q - (k - 1)) / c) if c > 0 else 0.0
    wre = 1 / (ses ** 2 + tau2)
    re = (wre * ys).sum() / wre.sum()
    re_se = np.sqrt(1 / wre.sum())
    qh = (wre * (ys - re) ** 2).sum() / (k - 1)
    hk_se = re_se * np.sqrt(max(qh, 1.0))
    return {"analysis": label, "k": k,
            "FE_RR": round(np.exp(fe), 4),
            "FE_lo": round(np.exp(fe - 1.96 * fe_se), 4),
            "FE_hi": round(np.exp(fe + 1.96 * fe_se), 4),
            "RE_RR": round(np.exp(re), 4),
            "RE_lo": round(np.exp(re - 1.96 * re_se), 4),
            "RE_hi": round(np.exp(re + 1.96 * re_se), 4),
            "HKSJ_RR": round(np.exp(re), 4),
            "HKSJ_lo": round(np.exp(re - 1.96 * hk_se), 4),
            "HKSJ_hi": round(np.exp(re + 1.96 * hk_se), 4),
            "Q": round(Q, 4), "p_Q": round(pQ, 4), "I2": round(I2, 1),
            "tau2": round(tau2, 6)}


meta_rows = []
for label, sel in [
        ("Primary: in-hospital mortality (eICU + MIMIC-IV)",
         [("eICU", "outcome_hosp", "primary"),
          ("MIMIC", "outcome_hosp", "primary")]),
        ("Sensitivity: eICU in-hospital + MIMIC-IV 28-day",
         [("eICU", "outcome_hosp", "primary"),
          ("MIMIC", "outcome_28d", "primary")]),
        ("Sensitivity: eICU in-hospital + MIMIC-IV 30-day",
         [("eICU", "outcome_hosp", "primary"),
          ("MIMIC", "outcome_30d", "primary")]),
        ("Estimator: IPCW on the prespecified covariate set",
         [("eICU", "outcome_hosp", "ipcw_primary"),
          ("MIMIC", "outcome_hosp", "ipcw_primary")]),
        ("Estimator: IPCW, reduced covariate set",
         [("eICU", "outcome_hosp", "ipcw_reduced"),
          ("MIMIC", "outcome_hosp", "ipcw_reduced")]),
        ("Estimator: entropy balancing, reduced covariate set",
         [("eICU", "outcome_hosp", "entropy"),
          ("MIMIC", "outcome_hosp", "entropy")]),
        ("Estimator: doubly robust (IPCW + outcome regression)",
         [("eICU", "outcome_hosp", "aipw"),
          ("MIMIC", "outcome_hosp", "aipw")])]:
    row = pool(label, sel)
    if row is None:
        print("meta skipped:", label, flush=True)
        continue
    meta_rows.append(row)
    print(row, flush=True)
pd.DataFrame(meta_rows).to_csv(D + r"\双库Meta_v5.csv", index=False,
                               encoding="utf-8-sig")

# ------------------------------------------------------------------ E-values
def limit_used(lo, hi):
    if not np.isfinite(lo) or not np.isfinite(hi):
        return ""
    if lo <= 1 <= hi:
        return "CI includes the null"
    return "upper" if hi < 1 else "lower"


ev_rows = []
for db, sp in SPECS.items():
    for oc in (["outcome_hosp"] if db == "eICU"
               else ["outcome_hosp", "outcome_28d", "outcome_30d"]):
        q = pick(prim, db=db, thr=THR, variant="strategy", outcome=oc,
                 method="primary", ambiguous="standard")
        if not len(q):
            continue
        q = q.iloc[0]
        pt, ci = L.e_value_ci(q.RR, q.RR_lo, q.RR_hi)
        ev_rows.append({"analysis": f"{db} {oc}", "RR": q.RR, "RR_lo": q.RR_lo,
                        "RR_hi": q.RR_hi, "E_value_point": round(pt, 3),
                        "E_value_CI": round(ci, 3),
                        "CI_limit_used": limit_used(q.RR_lo, q.RR_hi),
                        "E_value_to_reach_RR_0.75":
                            round(L.e_value_to_explain(q.RR, 0.75), 3),
                        "E_value_to_reach_RR_0.60":
                            round(L.e_value_to_explain(q.RR, 0.60), 3)})
mt = pd.DataFrame(meta_rows)
if len(mt):
    r = mt.iloc[0]
    pt, ci = L.e_value_ci(r.FE_RR, r.FE_lo, r.FE_hi)
    ev_rows.append({"analysis": "Pooled in-hospital (FE)", "RR": r.FE_RR,
                    "RR_lo": r.FE_lo, "RR_hi": r.FE_hi,
                    "E_value_point": round(pt, 3), "E_value_CI": round(ci, 3),
                    "CI_limit_used": limit_used(r.FE_lo, r.FE_hi),
                    "E_value_to_reach_RR_0.75":
                        round(L.e_value_to_explain(r.FE_RR, 0.75), 3),
                    "E_value_to_reach_RR_0.60":
                        round(L.e_value_to_explain(r.FE_RR, 0.60), 3)})
pd.DataFrame(ev_rows).to_csv(D + r"\E_value_v5.csv", index=False,
                             encoding="utf-8-sig")
print(pd.DataFrame(ev_rows).to_string(index=False))
print("saved")

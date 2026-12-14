# -*- coding: utf-8 -*-
"""Sensitivity analyses and weight diagnostics for the v5 cohorts.

All estimates use 1000 bootstrap replicates so that the main analysis and
the sensitivity analyses agree to the last reported digit.  The alternative
grace-period death attribution is described by what it does, not by the
version of the code in which it was introduced.
"""
import warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd
import ccw_v5_lib as L

D = L.D
THR = 12
B = 1000

SPECS = {
    "eICU": dict(loader=L.load_eicu, cont=L.EICU_CONT, cats=L.EICU_CATS,
                 clus="hospitalid", bal=L.BAL_EICU, ipcw=L.IPCW_EICU,
                 prim=L.PRIMARY_EICU),
    "MIMIC": dict(loader=L.load_mimic, cont=L.MIMIC_CONT, cats=L.MIMIC_CATS,
                  clus="stay_id", bal=L.BAL_MIMIC, ipcw=L.IPCW_MIMIC,
                  prim=L.PRIMARY_MIMIC),
}

rows = []


def base_sub(db, sp, thr=THR, rule="standard"):
    d = sp["loader"]()
    sub = d[d.mgbs.notna() & (d.mgbs >= thr)]
    return L.apply_exposure_rule(sub, ambiguous=rule)


def run(db, sp, sub, label, kw, B=B, variant="strategy", outcome="outcome_hosp",
        legacy=False):
    if sub is None or len(sub) < 60:
        print("skip", db, label, flush=True)
        return
    long = L.build_ccw(sub, variant=variant, outcome=outcome,
                       legacy_grace_death=legacy)
    try:
        est = L.effects(long, sp["cont"], sp["cats"], **kw)
        if est is None:
            print("skip (no est)", db, label, flush=True)
            return
        boot = L.bootstrap(long, sp["cont"], sp["cats"], sp["clus"], B=B, **kw)
        if len(boot) < 50:
            print("skip (few boot)", db, label, flush=True)
            return
        r = L.summarise(est, boot, f"{db} | mGBS>={THR} | {outcome} | {label}")
        r.update({"db": db, "outcome": outcome, "variant_name": label,
                  "n": len(sub)})
        rows.append(r)
        print(f"{r['analysis']:72s} RR {r['RR']} ({r['RR_lo']}-{r['RR_hi']}) "
              f"n={len(sub)}", flush=True)
    except Exception as ex:
        print("FAIL", db, label, ex, flush=True)


for db, sp in SPECS.items():
    sub = base_sub(db, sp)
    prim = dict(method="entropy", entropy_cols=sp["prim"])
    run(db, sp, sub, "no weight truncation", prim)
    run(db, sp, sub, "truncate at 99th percentile",
        dict(prim, truncate=0.99))
    run(db, sp, sub, "truncate at 95th percentile",
        dict(prim, truncate=0.95))
    run(db, sp, sub, "exclude albumin, lactate and INR",
        dict(prim, drop_high_missing=True))
    run(db, sp, sub, "no missingness indicators",
        dict(prim, add_indicators=False))
    run(db, sp, sub, "deaths within the grace period attributed to both arms",
        prim, legacy=True)
    run(db, sp, sub, "IPCW instead of entropy balancing",
        dict(method="ipcw", ipcw_cols=sp["prim"]))
    # principal diagnosis only
    if "primary_dx" in sub.columns:
        sp_dx = sub[sub.primary_dx == 1]
        if len(sp_dx) >= 60:
            run(db, sp, sp_dx, "principal diagnosis only", prim)
    # eICU-specific restrictions
    if db == "eICU":
        if "rn_hosp_stay" in sub.columns:
            run(db, sp, sub[sub.rn_hosp_stay == 1],
                "first ICU stay of the hospitalisation", prim)
        if "rn_patient_stay" in sub.columns:
            run(db, sp, sub[sub.rn_patient_stay == 1],
                "first ICU stay of the patient", prim)
        if "hosp_egd_stays" in sub.columns:
            run(db, sp, sub[sub.hosp_egd_stays >= 5],
                "hospitals reporting >=5 endoscopy stays", prim)
            run(db, sp, sub[sub.hosp_egd_stays >= 20],
                "hospitals reporting >=20 endoscopy stays", prim)

    # ---------------- multiple imputation is run separately (slow)
    # see run_mice_v5.py

res = pd.DataFrame(rows)
res.to_csv(D + r"\敏感性分析_v5.csv", index=False, encoding="utf-8-sig")

# ---------------------------------------------------------------- diagnostics
diag = []
for db, sp in SPECS.items():
    sub = base_sub(db, sp)
    long = L.build_ccw(sub, variant="strategy", outcome="outcome_hosp")
    est = L.effects(long, sp["cont"], sp["cats"], method="entropy",
                    entropy_cols=sp["prim"], return_weights=True)
    for arm in ["urgent", "standard"]:
        idx, wt = est["weights"][arm]
        pos = wt[wt > 0]
        ess = (pos.sum() ** 2) / (pos ** 2).sum()
        diag.append({"db": db, "arm": arm, "n_uncensored": len(pos),
                     "min": round(pos.min(), 3),
                     "p25": round(np.quantile(pos, .25), 3),
                     "median": round(np.median(pos), 3),
                     "p75": round(np.quantile(pos, .75), 3),
                     "p99": round(np.quantile(pos, .99), 3),
                     "max": round(pos.max(), 3), "ESS": round(ess, 1)})
    # post-weighting balance for the primary specification
    smd, ess2 = L.weighted_smd(long, sp["cont"], sp["cats"], sp["prim"],
                               method="entropy")
    smd.insert(0, "db", db)
    smd.to_csv(D + rf"\SMD平衡性表_v5_{db}.csv", index=False,
               encoding="utf-8-sig")
    worst = smd.reindex(smd.smd_weighted.abs().sort_values(
        ascending=False).index).head(3)
    print(f"{db} primary (entropy) max |SMD| = "
          f"{smd.smd_weighted.abs().max():.3f} "
          f"[{', '.join(f'{a}={b:+.3f}' for a, b in zip(worst.covariate, worst.smd_weighted))}] "
          f"ESS urgent={ess2['urgent']:.1f} standard={ess2['standard']:.1f}",
          flush=True)
pd.DataFrame(diag).to_csv(D + r"\权重分布诊断_v5.csv", index=False,
                          encoding="utf-8-sig")
print(pd.DataFrame(diag).to_string(index=False))
print("saved", len(res), "sensitivity rows")

# -*- coding: utf-8 -*-
"""Primary, threshold, estimator, exposure-rule and variant analyses, v5.

Changes relative to run_primary_v4.py
-------------------------------------
* Exposure ascertainment for MIMIC-IV now uses the chartdate classification
  (``ambiguous``), so the 257 patients whose only endoscopy evidence was an
  ICD code are no longer removed by a post-baseline criterion.
* Every estimate uses 1000 bootstrap replicates, so the main analysis, the
  alternative estimators and the sensitivity analyses agree to the last
  reported digit.
* The reduced-covariate entropy balancing estimate is produced for both
  databases and tagged so that it can be reported in the text and in
  Figure 2.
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
                 prim=L.PRIMARY_EICU, outcomes=["outcome_hosp"]),
    "MIMIC": dict(loader=L.load_mimic, cont=L.MIMIC_CONT, cats=L.MIMIC_CATS,
                  clus="stay_id", bal=L.BAL_MIMIC, ipcw=L.IPCW_MIMIC,
                  prim=L.PRIMARY_MIMIC,
                  outcomes=["outcome_hosp", "outcome_30d", "outcome_28d"]),
}

rows = []


def run(db, sp, thr, variant, outcome, ambiguous, method, label, tag):
    d = sp["loader"]()
    sub = d[d.mgbs.notna() & (d.mgbs >= thr)]
    sub = L.apply_exposure_rule(sub, ambiguous=ambiguous)
    if len(sub) < 60:
        print("skip (too small)", db, thr, label, flush=True)
        return
    long = L.build_ccw(sub, variant=variant, outcome=outcome)
    kw = {}
    if method == "primary":
        kw = dict(method="entropy", entropy_cols=sp["prim"])
    elif method == "ipcw_primary":
        kw = dict(method="ipcw", ipcw_cols=sp["prim"])
    elif method == "ipcw_reduced":
        kw = dict(method="ipcw", ipcw_cols=sp["ipcw"])
    elif method == "ipcw_full":
        kw = dict(method="ipcw")
    elif method == "entropy":
        kw = dict(method="entropy", entropy_cols=sp["bal"])
    elif method == "aipw":
        kw = dict(method="aipw", ipcw_cols=sp["prim"])
    else:
        raise ValueError(method)
    try:
        est = L.effects(long, sp["cont"], sp["cats"], **kw)
        if est is None:
            print("skip (no estimate)", db, thr, label, flush=True)
            return
        boot = L.bootstrap(long, sp["cont"], sp["cats"], sp["clus"], B=B, **kw)
        if len(boot) < 50:
            print("skip (few bootstrap)", db, thr, label, flush=True)
            return
        r = L.summarise(est, boot, f"{db} | mGBS>={thr} | {outcome} | {label}")
        r.update({"db": db, "thr": thr, "variant": variant, "outcome": outcome,
                  "ambiguous": ambiguous, "method": method, "tag": tag,
                  "n": len(sub),
                  "n_urgent": int(((long.arm == "urgent") &
                                   (long.censored == 0)).sum()),
                  "n_standard": int(((long.arm == "standard") &
                                     (long.censored == 0)).sum()),
                  "ev_urgent": int(long[(long.arm == "urgent") &
                                        (long.censored == 0)].event.sum()),
                  "ev_standard": int(long[(long.arm == "standard") &
                                          (long.censored == 0)].event.sum())})
        rows.append(r)
        print(f"{r['analysis']:74s} RR {r['RR']} ({r['RR_lo']}-{r['RR_hi']}) "
              f"n={r['n']} urgent={r['n_urgent']}/{r['ev_urgent']}", flush=True)
    except Exception as ex:
        print("FAIL", db, thr, label, ex, flush=True)


for db, sp in SPECS.items():
    prim_rule = "standard"
    # ---------------- primary: entropy balancing on the prespecified set
    run(db, sp, THR, "strategy", "outcome_hosp", prim_rule,
        "primary", "primary (entropy balancing, prespecified set)", "primary")
    # ---------------- estimator comparison
    for meth, lab in [("ipcw_primary",
                       "IPCW on the prespecified covariate set"),
                      ("ipcw_reduced", "IPCW, reduced covariate set"),
                      ("ipcw_full", "IPCW, full covariate set"),
                      ("entropy", "entropy balancing, reduced covariate set"),
                      ("aipw", "doubly robust (IPCW + outcome regression)")]:
        run(db, sp, THR, "strategy", "outcome_hosp", prim_rule, meth, lab,
            "estimator")
    # ---------------- exposure-ascertainment rules
    if db == "MIMIC":
        for rule, lab in [("urgent", "indeterminate ICD timing imputed as early"),
                          ("exclude", "indeterminate ICD timing excluded")]:
            run(db, sp, THR, "strategy", "outcome_hosp", rule, "primary",
                lab, "exposure")
    # ---------------- strict variant
    run(db, sp, THR, "strict", "outcome_hosp", prim_rule, "primary",
        "strict comparator (endoscopy 6-24 h)", "variant")
    # ---------------- threshold ladder
    for thr in [10, 14]:
        run(db, sp, thr, "strategy", "outcome_hosp", prim_rule, "primary",
            f"threshold mGBS>={thr}", "threshold")
    # ---------------- other mortality endpoints
    for oc in sp["outcomes"]:
        if oc == "outcome_hosp":
            continue
        run(db, sp, THR, "strategy", oc, prim_rule, "primary",
            f"endpoint {oc}", "endpoint")

res = pd.DataFrame(rows)
res.to_csv(D + r"\CCW主分析_v5.csv", index=False, encoding="utf-8-sig")
print("\nsaved", len(res), "rows")

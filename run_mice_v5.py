# -*- coding: utf-8 -*-
"""Multiple imputation (m = 5) with Rubin's rules, v5.

Each imputation is bootstrapped separately; the point estimates and the
within-imputation variances are then pooled with Rubin's rules.  Averaging
the bootstrap draws across imputations divides the variance by m and
shrinks the standard error by sqrt(m), which is the error this procedure
avoids.
"""
import warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd
import ccw_v5_lib as L

D = L.D
THR = 12
B = 200  # 200 replicates x 5 imputations = 1000 bootstrap replicates in total

SPECS = {
    "eICU": dict(loader=L.load_eicu, cont=L.EICU_CONT, cats=L.EICU_CATS,
                 clus="hospitalid", ipcw=L.IPCW_EICU, prim=L.PRIMARY_EICU),
    "MIMIC": dict(loader=L.load_mimic, cont=L.MIMIC_CONT, cats=L.MIMIC_CATS,
                  clus="stay_id", ipcw=L.IPCW_MIMIC, prim=L.PRIMARY_MIMIC),
}

rows = []
for db, sp in SPECS.items():
    d = sp["loader"]()
    sub = L.apply_exposure_rule(d[d.mgbs.notna() & (d.mgbs >= THR)],
                                ambiguous="standard")
    long = L.build_ccw(sub, variant="strategy", outcome="outcome_hosp")
    ests, boots = [], []
    for k in range(5):
        kw = dict(method="entropy", entropy_cols=sp["prim"], impute="mice",
                  seed=100 + k)
        e = L.effects(long, sp["cont"], sp["cats"], **kw)
        if e is None:
            print(db, "imputation", k, "no estimate", flush=True)
            continue
        b = L.bootstrap(long, sp["cont"], sp["cats"], sp["clus"], B=B, **kw)
        if len(b) < 50:
            print(db, "imputation", k, "few bootstrap", flush=True)
            continue
        ests.append(e)
        boots.append(b)
        print(f"{db} imputation {k}: RR {np.exp(e['RR_log']):.4f} "
              f"boot SD {np.std(b['RR_log'].values, ddof=1):.4f}", flush=True)
    if len(ests) >= 2:
        p = L.rubin_pool(ests, boots)
        rows.append({"db": db, "outcome": "outcome_hosp",
                     "variant_name": "multiple imputation (m=5)",
                     "n": len(sub), "m": len(ests),
                     "RR": round(p["RR"], 4), "RR_lo": round(p["RR_lo"], 4),
                     "RR_hi": round(p["RR_hi"], 4),
                     "mi_W": round(p["W"], 6), "mi_B": round(p["B"], 6),
                     "mi_T": round(p["T"], 6),
                     "se_within": round(np.sqrt(p["W"]), 4),
                     "se_total": round(np.sqrt(p["T"]), 4),
                     "n_boot": B * len(ests)})
        print(f"{db} POOLED RR {p['RR']:.4f} ({p['RR_lo']:.4f}-{p['RR_hi']:.4f})"
              f"  W={p['W']:.5f} B={p['B']:.5f} T={p['T']:.5f}", flush=True)
pd.DataFrame(rows).to_csv(D + r"\多重插补_v5.csv", index=False,
                          encoding="utf-8-sig")
print(pd.DataFrame(rows).to_string(index=False))
print("saved")

# -*- coding: utf-8 -*-
"""Unweighted missingness of the laboratory covariates by emulated arm.

The weighted table shows identical missingness in the two arms because the
missingness indicators are balanced exactly.  What is clinically informative
is the *unweighted* pattern among the uncensored clones, which is what the
unweighted standardised mean difference in Figure 3 reflects.
"""
import warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd
import ccw_v5_lib as L

D = L.D
THR = 12

SPECS = {
    "eICU": dict(loader=L.load_eicu, vars_=["lactate", "albumin", "inr"]),
    "MIMIC": dict(loader=L.load_mimic, vars_=["lactate", "albumin", "inr"]),
}

rows = []
for db, sp in SPECS.items():
    d = sp["loader"]()
    sub = L.apply_exposure_rule(d[d.mgbs.notna() & (d.mgbs >= THR)],
                                ambiguous="standard")
    long = L.build_ccw(sub, variant="strategy", outcome="outcome_hosp")
    for v in sp["vars_"]:
        if v not in long.columns:
            continue
        for arm in ["urgent", "standard"]:
            m = (long.arm == arm) & (long.censored == 0)
            x = long.loc[m, v]
            n_miss = int(x.isna().sum())
            rows.append({"db": db, "variable": v, "arm": arm,
                         "n_uncensored": int(m.sum()),
                         "n_missing": n_miss,
                         "pct_missing": round(100.0 * n_miss / max(m.sum(), 1),
                                              1)})
            print(db, v, arm, int(m.sum()), n_miss,
                  round(100.0 * n_miss / max(m.sum(), 1), 1), flush=True)

out = pd.DataFrame(rows)
out.to_csv(D + r"\缺失率按臂_v5.csv", index=False, encoding="utf-8-sig")
print(out.to_string(index=False))
print("saved")

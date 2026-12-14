# -*- coding: utf-8 -*-
"""Effective sample size for the two entropy balancing specifications.

The primary specification balances the full prespecified covariate set; the
reduced specification balances only the core clinical confounders.  Reporting
both makes the trade-off between exact balance and precision visible.
"""
import warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd
import ccw_v5_lib as L

D = L.D
THR = 12

SPECS = {
    "eICU": dict(loader=L.load_eicu, cont=L.EICU_CONT, cats=L.EICU_CATS,
                 prim=L.PRIMARY_EICU, bal=L.BAL_EICU),
    "MIMIC": dict(loader=L.load_mimic, cont=L.MIMIC_CONT, cats=L.MIMIC_CATS,
                  prim=L.PRIMARY_MIMIC, bal=L.BAL_MIMIC),
}

rows = []
for db, sp in SPECS.items():
    d = sp["loader"]()
    sub = L.apply_exposure_rule(d[d.mgbs.notna() & (d.mgbs >= THR)],
                                ambiguous="standard")
    long = L.build_ccw(sub, variant="strategy", outcome="outcome_hosp")
    for spec, cols in [("primary", sp["prim"]), ("reduced", sp["bal"])]:
        smd, ess = L.weighted_smd(long, sp["cont"], sp["cats"], cols,
                                  method="entropy")
        for arm in ["urgent", "standard"]:
            rows.append({"db": db, "arm": arm, "spec": spec,
                         "n_constraints": len(cols),
                         "n_uncensored": int(((long.arm == arm) &
                                              (long.censored == 0)).sum()),
                         "ESS": round(float(ess[arm]), 1),
                         "max_abs_smd": round(float(smd.smd_weighted.abs()
                                                    .max()), 4)})
        print(db, spec, "constraints", len(cols), "max weighted |SMD|",
              round(float(smd.smd_weighted.abs().max()), 4),
              "ESS urgent", round(float(ess["urgent"]), 1), flush=True)

out = pd.DataFrame(rows)
out.to_csv(D + r"\ESS对比_v5.csv", index=False, encoding="utf-8-sig")
print(out.to_string(index=False))
print("saved")

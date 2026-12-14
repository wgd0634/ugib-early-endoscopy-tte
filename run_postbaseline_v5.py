# -*- coding: utf-8 -*-
"""Reproduce the post-baseline exclusion that the present analysis avoids.

Restricting the MIMIC-IV high-risk cohort to patients whose endoscopy has a
minute-level timestamp uses an event that occurs after time zero to define
eligibility.  This script quantifies how much that exclusion changes the
estimate, on the same data and with the same outcome definition as the
primary analysis.
"""
import warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd
import ccw_v5_lib as L

D = L.D
THR = 12
B = 1000

sp = dict(cont=L.MIMIC_CONT, cats=L.MIMIC_CATS, clus="stay_id",
          prim=L.PRIMARY_MIMIC)

d = L.load_mimic()
elig = L.apply_exposure_rule(d[d.mgbs.notna() & (d.mgbs >= THR)],
                             ambiguous="standard")
sub = elig[elig.icd_class == "timestamp"].copy()
print("eligible high-risk cohort:", len(elig), flush=True)
print("timestamped only:", len(sub), flush=True)

rows = []
for outcome in ["outcome_hosp", "outcome_28d", "outcome_30d"]:
    long = L.build_ccw(sub, variant="strategy", outcome=outcome)
    for method, kw in [("entropy balancing", dict(method="entropy",
                                                  entropy_cols=sp["prim"])),
                       ("IPCW, prespecified set",
                        dict(method="ipcw", ipcw_cols=sp["prim"]))]:
        est = L.effects(long, sp["cont"], sp["cats"], **kw)
        if est is None:
            print("no estimate", outcome, method, flush=True)
            continue
        boot = L.bootstrap(long, sp["cont"], sp["cats"], sp["clus"], B=B, **kw)
        if len(boot) < 50:
            print("few bootstrap", outcome, method, flush=True)
            continue
        r = L.summarise(est, boot, f"timestamped only | {outcome} | {method}")
        r.update({"outcome": outcome, "method": method, "n": len(sub),
                  "n_urgent": int(((long.arm == "urgent") &
                                   (long.censored == 0)).sum()),
                  "n_standard": int(((long.arm == "standard") &
                                      (long.censored == 0)).sum()),
                  "ev_urgent": int(long[(long.arm == "urgent") &
                                        (long.censored == 0)].event.sum()),
                  "ev_standard": int(long[(long.arm == "standard") &
                                          (long.censored == 0)].event.sum())})
        rows.append(r)
        print(f"{r['analysis']:70s} RR {r['RR']} ({r['RR_lo']}-{r['RR_hi']}) "
              f"urgent={r['n_urgent']}/{r['ev_urgent']}", flush=True)

pd.DataFrame(rows).to_csv(D + r"\后基线排除对比_v5.csv", index=False,
                          encoding="utf-8-sig")
print(pd.DataFrame(rows)[["outcome", "method", "n", "n_urgent", "ev_urgent",
                          "RR", "RR_lo", "RR_hi"]].to_string(index=False))
print("saved")

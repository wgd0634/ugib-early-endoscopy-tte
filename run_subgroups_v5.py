# -*- coding: utf-8 -*-
"""Subgroup analyses for the v5 cohorts."""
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
                 clus="hospitalid", ipcw=L.IPCW_EICU, prim=L.PRIMARY_EICU),
    "MIMIC": dict(loader=L.load_mimic, cont=L.MIMIC_CONT, cats=L.MIMIC_CATS,
                  clus="stay_id", ipcw=L.IPCW_MIMIC, prim=L.PRIMARY_MIMIC),
}

rows = []
for db, sp in SPECS.items():
    d = sp["loader"]()
    sub = d[d.mgbs.notna() & (d.mgbs >= THR)]
    sub = L.apply_exposure_rule(sub, ambiguous="standard").copy()

    defs = [("Overall", np.ones(len(sub), dtype=bool)),
            ("Variceal bleeding", sub.variceal == 1),
            ("Non-variceal bleeding", sub.variceal == 0),
            ("Cirrhosis", sub.cirrhosis == 1),
            ("No cirrhosis", sub.cirrhosis == 0),
            ("INR > 1.5", sub.inr > 1.5),
            ("INR <= 1.5", sub.inr <= 1.5),
            ("Systolic BP < 90 mmHg", sub.min_sbp < 90),
            ("Systolic BP >= 90 mmHg", sub.min_sbp >= 90)]
    if db == "MIMIC":
        defs.append(("Principal diagnosis", sub.primary_dx == 1))
    for name, mask in defs:
        s = sub[mask]
        if len(s) < 60:
            print("skip", db, name, len(s), flush=True)
            continue
        long = L.build_ccw(s, variant="strategy", outcome="outcome_hosp")
        u = long[(long.arm == "urgent") & (long.censored == 0)]
        st = long[(long.arm == "standard") & (long.censored == 0)]
        if len(u) < 10 or len(st) < 10 or u.event.sum() == 0 or st.event.sum() == 0:
            print("skip (cells)", db, name, len(u), len(st), flush=True)
            continue
        # Subgroup strata are too small for entropy balancing on the full
        # prespecified constraint set, so the exploratory subgroup analyses
        # use inverse probability weighting on the reduced covariate set.
        kw = dict(method="ipcw", ipcw_cols=sp["ipcw"])
        try:
            est = L.effects(long, sp["cont"], sp["cats"], **kw)
            if est is None:
                continue
            boot = L.bootstrap(long, sp["cont"], sp["cats"], sp["clus"], B=B, **kw)
            if len(boot) < 50:
                continue
            r = L.summarise(est, boot, f"{db} | {name}")
            r.update({"db": db, "subgroup": name, "n": len(s),
                      "n_urgent": len(u), "n_standard": len(st),
                      "ev_urgent": int(u.event.sum()),
                      "ev_standard": int(st.event.sum()),
                      "method": "IPCW, reduced covariate set"})
            rows.append(r)
            print(f"{db:6s} {name:26s} RR {r['RR']} ({r['RR_lo']}-{r['RR_hi']}) "
                  f"n={len(s)} urgent={len(u)}/{int(u.event.sum())}", flush=True)
        except Exception as ex:
            print("FAIL", db, name, ex, flush=True)

pd.DataFrame(rows).to_csv(D + r"\亚组分析_v5.csv", index=False,
                          encoding="utf-8-sig")
print("saved", len(rows))

# -*- coding: utf-8 -*-
"""Secondary and process outcomes for the v5 cohorts.

Binary outcomes are analysed on the clone-censor-weight pseudo-population
with entropy-balancing weights; continuous outcomes use the same weights and
report a weighted mean difference.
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
                 clus="hospitalid", ipcw=L.IPCW_EICU, prim=L.PRIMARY_EICU,
                 binary=["ppi_24h", "laparotomy"],
                 continuous=["prbc_units_24h", "icu_los_days"]),
    "MIMIC": dict(loader=L.load_mimic, cont=L.MIMIC_CONT, cats=L.MIMIC_CATS,
                  clus="stay_id", ipcw=L.IPCW_MIMIC, prim=L.PRIMARY_MIMIC,
                  binary=["ppi_24h", "octreotide_24h", "endo_haemostasis",
                          "arterial_embolisation", "surgery_haemostasis",
                          "ppi_any", "octreotide_any"],
                  continuous=["prbc_units_24h", "icu_free_days_28",
                              "vent_free_days_28", "vaso_free_days_28"]),
}

rows = []
for db, sp in SPECS.items():
    d = sp["loader"]()
    sub = d[d.mgbs.notna() & (d.mgbs >= THR)]
    sub = L.apply_exposure_rule(sub, ambiguous="standard").copy()

    for oc in sp["binary"] + sp["continuous"]:
        if oc not in sub.columns:
            print("missing column", db, oc, flush=True)
            continue
        is_cont = oc in sp["continuous"]
        s = sub[sub[oc].notna()].copy()
        if len(s) < 60:
            print("skip (small)", db, oc, len(s), flush=True)
            continue
        # censoring is always driven by in-hospital death and the endoscopy
        # timing; the outcome column only supplies the value of y
        long = L.build_ccw(s, variant="strategy", outcome="outcome_hosp",
                           continuous=True)
        lut = s.set_index("id")[oc]
        long["y"] = np.where(long["censored"] == 1, np.nan,
                             pd.to_numeric(long["id"].map(lut), errors="coerce"))
        kw = dict(method="entropy", entropy_cols=sp["prim"], continuous=is_cont)
        try:
            est = L.effects(long, sp["cont"], sp["cats"], **kw)
            if est is None:
                print("no est", db, oc, flush=True)
                continue
            boot = L.bootstrap(long, sp["cont"], sp["cats"], sp["clus"], B=B, **kw)
            if len(boot) < 50:
                continue
            r = L.summarise(est, boot, f"{db} | {oc}", continuous=is_cont)
            r.update({"db": db, "outcome": oc,
                      "type": "continuous" if is_cont else "binary",
                      "n": len(s)})
            rows.append(r)
            if is_cont:
                print(f"{db:6s} {oc:22s} urgent {r['risk_urgent']:.2f} vs "
                      f"standard {r['risk_standard']:.2f}  diff {r['RD']:.2f} "
                      f"({r['RD_lo']:.2f} to {r['RD_hi']:.2f})", flush=True)
            else:
                print(f"{db:6s} {oc:22s} urgent {r['risk_urgent']*100:.1f}% vs "
                      f"standard {r['risk_standard']*100:.1f}%  RD "
                      f"{r['RD']*100:.1f}% ({r['RD_lo']*100:.1f} to "
                      f"{r['RD_hi']*100:.1f})", flush=True)
        except Exception as ex:
            print("FAIL", db, oc, ex, flush=True)

pd.DataFrame(rows).to_csv(D + r"\次要结局_v5.csv", index=False,
                          encoding="utf-8-sig")
print("saved", len(rows))

# -*- coding: utf-8 -*-
"""Baseline tables (by database and by assigned strategy), endoscopy timing
and crude time-band mortality for the v5 cohorts."""
import warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd
import ccw_v5_lib as L

D = L.D
THR = 12

SPECS = {
    "eICU": dict(loader=L.load_eicu, cont=L.EICU_CONT, cats=L.EICU_CATS,
                 clus="hospitalid", ipcw=L.IPCW_EICU, bal=L.BAL_EICU,
                 prim=L.PRIMARY_EICU,
                 cont_cols=["age_num", "bun", "hgb", "min_sbp", "max_hr",
                            "creatinine", "inr", "platelets", "albumin",
                            "lactate", "gcs", "apachescore", "mgbs"],
                 bin_cols=["vasopressor", "inv_mv", "cirrhosis", "chf",
                           "diabetes", "variceal", "ppi_24h", "laparotomy"],
                 cat_cols=["gender", "eth5", "unittype"]),
    "MIMIC": dict(loader=L.load_mimic, cont=L.MIMIC_CONT, cats=L.MIMIC_CATS,
                  clus="stay_id", ipcw=L.IPCW_MIMIC, bal=L.BAL_MIMIC,
                  prim=L.PRIMARY_MIMIC,
                  cont_cols=["age", "bun", "hgb", "min_sbp", "max_hr",
                             "creatinine", "inr", "platelets", "albumin",
                             "lactate", "gcs", "mgbs"],
                  bin_cols=["vasopressor", "inv_mv", "cirrhosis", "chf",
                            "diabetes", "variceal", "ppi_24h", "octreotide_24h",
                            "endo_haemostasis", "arterial_embolisation",
                            "surgery_haemostasis"],
                  cat_cols=["gender", "race5"]),
}

LABEL = {
    "age_num": "Age, years", "age": "Age, years", "bun": "Blood urea nitrogen, mg/dL",
    "hgb": "Haemoglobin, g/dL", "min_sbp": "Lowest systolic blood pressure, mmHg",
    "max_hr": "Highest heart rate, beats/min", "creatinine": "Creatinine, mg/dL",
    "inr": "International normalised ratio", "platelets": "Platelet count, x10^9/L",
    "albumin": "Albumin, g/dL", "lactate": "Lactate, mmol/L",
    "gcs": "Glasgow Coma Scale", "apachescore": "APACHE IV score",
    "mgbs": "Modified Glasgow-Blatchford score",
    "vasopressor": "Vasopressor infusion", "inv_mv": "Invasive mechanical ventilation",
    "cirrhosis": "Cirrhosis", "chf": "Congestive heart failure",
    "diabetes": "Diabetes mellitus", "variceal": "Variceal bleeding",
    "ppi_24h": "Proton pump inhibitor within 24 h",
    "octreotide_24h": "Octreotide within 24 h",
    "endo_haemostasis": "Endoscopic haemostasis",
    "arterial_embolisation": "Transcatheter arterial embolisation",
    "surgery_haemostasis": "Surgery for haemostasis",
    "laparotomy": "Exploratory laparotomy",
}

# Post-baseline process measures.  These are consequences of the assigned
# strategy, not baseline confounders, so they are excluded from the
# covariate-balance table and reported as secondary outcomes instead.
PROCESS = {"ppi_24h", "octreotide_24h", "endo_haemostasis",
           "arterial_embolisation", "surgery_haemostasis", "laparotomy"}


def wq(x, w, q):
    o = np.argsort(x)
    x, w = np.asarray(x)[o], np.asarray(w)[o]
    c = np.cumsum(w) / w.sum()
    return float(np.interp(q, c, x))


def wmed_iqr(x, w):
    return wq(x, w, .5), wq(x, w, .25), wq(x, w, .75)


def smd(x1, w1, x0, w0):
    def wm(x, w):
        return np.average(x, weights=w)

    def wv(x, w):
        m = wm(x, w)
        return np.average((x - m) ** 2, weights=w)
    den = np.sqrt((wv(x1, w1) + wv(x0, w0)) / 2)
    return 0.0 if den == 0 else (wm(x1, w1) - wm(x0, w0)) / den


# ------------------------------------------------- Table 2: by database
base_rows = []
for db, sp in SPECS.items():
    d = sp["loader"]()
    sub = L.apply_exposure_rule(d[d.mgbs.notna() & (d.mgbs >= THR)],
                                ambiguous="standard").copy()
    n = len(sub)
    base_rows.append({"db": db, "characteristic": "__N__", "value": str(n),
                      "missing": ""})
    for c in sp["cont_cols"]:
        if c not in sub.columns:
            continue
        x = pd.to_numeric(sub[c], errors="coerce")
        miss = int(x.isna().sum())
        x = x.dropna()
        if not len(x):
            continue
        base_rows.append({"db": db, "characteristic": LABEL.get(c, c),
                          "value": f"{x.median():.1f} ({x.quantile(.25):.1f}-"
                                   f"{x.quantile(.75):.1f})",
                          "missing": f"{miss} ({100*miss/n:.1f}%)"})
    for c in sp["bin_cols"]:
        if c not in sub.columns:
            continue
        x = pd.to_numeric(sub[c], errors="coerce")
        miss = int(x.isna().sum())
        k = int(x.fillna(0).sum())
        base_rows.append({"db": db, "characteristic": LABEL.get(c, c),
                          "value": f"{k} ({100*k/n:.1f}%)",
                          "missing": f"{miss} ({100*miss/n:.1f}%)" if miss else ""})
    for c in sp["cat_cols"]:
        if c not in sub.columns:
            continue
        for lvl, k in sub[c].value_counts().items():
            base_rows.append({"db": db,
                              "characteristic": f"{c}: {lvl}",
                              "value": f"{k} ({100*k/n:.1f}%)", "missing": ""})
    for c in ["prbc_units_24h", "icu_los_days", "icu_free_days_28",
              "vent_free_days_28", "vaso_free_days_28"]:
        if c in sub.columns:
            x = pd.to_numeric(sub[c], errors="coerce").dropna()
            if len(x):
                base_rows.append({"db": db, "characteristic": c,
                                  "value": f"{x.mean():.2f} (SD {x.std():.2f}); "
                                           f"median {x.median():.1f} "
                                           f"({x.quantile(.25):.1f}-"
                                           f"{x.quantile(.75):.1f})",
                                  "missing": ""})
    for c in ["egd_min"]:
        if c in sub.columns:
            x = pd.to_numeric(sub[c], errors="coerce")
            e6 = x[(x >= 0) & (x <= 360)]
            e24 = x[(x > 360) & (x <= 1440)]
            base_rows.append({"db": db, "characteristic": "Endoscopy within 6 h",
                              "value": f"{len(e6)} ({100*len(e6)/n:.1f}%)",
                              "missing": ""})
            base_rows.append({"db": db, "characteristic": "Endoscopy 6-24 h",
                              "value": f"{len(e24)} ({100*len(e24)/n:.1f}%)",
                              "missing": ""})
            if len(e6):
                base_rows.append({"db": db,
                                  "characteristic": "Time to endoscopy, <=6 h, h",
                                  "value": f"{e6.median()/60:.2f} "
                                           f"({e6.quantile(.25)/60:.2f}-"
                                           f"{e6.quantile(.75)/60:.2f})",
                                  "missing": ""})
            if len(e24):
                base_rows.append({"db": db,
                                  "characteristic": "Time to endoscopy, 6-24 h, h",
                                  "value": f"{e24.median()/60:.2f} "
                                           f"({e24.quantile(.25)/60:.2f}-"
                                           f"{e24.quantile(.75)/60:.2f})",
                                  "missing": ""})
    for oc in ["outcome_hosp", "outcome_30d", "outcome_28d"]:
        if oc in sub.columns and sub[oc].notna().any():
            k = int(pd.to_numeric(sub[oc], errors="coerce").fillna(0).sum())
            base_rows.append({"db": db, "characteristic": oc,
                              "value": f"{k} ({100*k/n:.1f}%)", "missing": ""})
pd.DataFrame(base_rows).to_csv(D + r"\基线特征表_v5.csv", index=False,
                               encoding="utf-8-sig")

# ------------------------------------- Supplementary Table S4: by strategy
strat_rows = []
for db, sp in SPECS.items():
    d = sp["loader"]()
    sub = L.apply_exposure_rule(d[d.mgbs.notna() & (d.mgbs >= THR)],
                                ambiguous="standard").copy()
    long = L.build_ccw(sub, variant="strategy", outcome="outcome_hosp")
    est = L.effects(long, sp["cont"], sp["cats"], method="entropy",
                    entropy_cols=sp["prim"], return_weights=True)
    w, X = est["design"]
    wu = np.zeros(len(w))
    ws = np.zeros(len(w))
    iu, wtu = est["weights"]["urgent"]
    is_, wts = est["weights"]["standard"]
    wu[iu] = wtu
    ws[is_] = wts
    mu = (w.arm.values == "urgent") & (wu > 0)
    ms = (w.arm.values == "standard") & (ws > 0)
    strat_rows.append({"db": db, "characteristic": "__N__",
                       "urgent": str(int(mu.sum())),
                       "standard": str(int(ms.sum())), "smd": ""})
    for c in sp["cont_cols"]:
        if c not in w.columns:
            continue
        x = pd.to_numeric(w[c], errors="coerce").values
        ok = np.isfinite(x)
        if ok.sum() < 20:
            continue
        a1, a2, a3 = wmed_iqr(x[mu & ok], wu[mu & ok])
        b1, b2, b3 = wmed_iqr(x[ms & ok], ws[ms & ok])
        strat_rows.append({"db": db, "characteristic": LABEL.get(c, c),
                           "urgent": f"{a1:.1f} ({a2:.1f}-{a3:.1f})",
                           "standard": f"{b1:.1f} ({b2:.1f}-{b3:.1f})",
                           "smd": f"{smd(x[mu & ok], wu[mu & ok], x[ms & ok], ws[ms & ok]):.3f}"})
    for c in sp["bin_cols"]:
        if c not in w.columns:
            continue
        if c in PROCESS:
            # post-baseline process measures, not baseline confounders
            continue
        x = pd.to_numeric(w[c], errors="coerce").fillna(0).values
        p1 = np.average(x[mu], weights=wu[mu])
        p0 = np.average(x[ms], weights=ws[ms])
        strat_rows.append({"db": db, "characteristic": LABEL.get(c, c),
                           "urgent": f"{100*p1:.1f}%",
                           "standard": f"{100*p0:.1f}%",
                           "smd": f"{smd(x[mu], wu[mu], x[ms], ws[ms]):.3f}"})
    for c in sp["cat_cols"]:
        if c not in w.columns:
            continue
        for lvl in w[c].dropna().unique():
            x = (w[c].values == lvl).astype(float)
            p1 = np.average(x[mu], weights=wu[mu])
            p0 = np.average(x[ms], weights=ws[ms])
            strat_rows.append({"db": db, "characteristic": f"{c}: {lvl}",
                               "urgent": f"{100*p1:.1f}%",
                               "standard": f"{100*p0:.1f}%",
                               "smd": f"{smd(x[mu], wu[mu], x[ms], ws[ms]):.3f}"})
    for c in ["miss_albumin", "miss_lactate", "miss_inr"]:
        if c in X.columns:
            x = X[c].values.astype(float)
            p1 = np.average(x[mu], weights=wu[mu])
            p0 = np.average(x[ms], weights=ws[ms])
            strat_rows.append({"db": db,
                               "characteristic": "Missing: " + c.replace("miss_", ""),
                               "urgent": f"{100*p1:.1f}%",
                               "standard": f"{100*p0:.1f}%",
                               "smd": f"{smd(x[mu], wu[mu], x[ms], ws[ms]):.3f}"})
pd.DataFrame(strat_rows).to_csv(D + r"\按策略基线特征_v5.csv", index=False,
                                encoding="utf-8-sig")

# ----------------------------------------- crude time-band mortality
# The bands are closed at the 6 h boundary on the early side and open on the
# late side, so that "0-3 h" + "3-6 h" reproduces exactly the primary
# exposure definition (endoscopy at or before 360 min) and "6-12 h" +
# "12-24 h" reproduces exactly the 6-24 h comparator group.  A ">24 h" band
# is included so that the rows sum to the cohort size.
BANDS = [("0-3 h", lambda x: (x >= 0) & (x < 180)),
         ("3-6 h", lambda x: (x >= 180) & (x <= 360)),
         ("6-12 h", lambda x: (x > 360) & (x <= 720)),
         ("12-24 h", lambda x: (x > 720) & (x <= 1440)),
         (">24 h", lambda x: x > 1440)]
band_rows = []
for db, sp in SPECS.items():
    d = sp["loader"]()
    sub = L.apply_exposure_rule(d[d.mgbs.notna() & (d.mgbs >= THR)],
                                ambiguous="standard").copy()
    x = pd.to_numeric(sub.egd_min, errors="coerce")
    for lab, fn in BANDS:
        m = fn(x)
        k = int(m.sum())
        dd = int(sub.outcome_hosp[m].sum())
        band_rows.append({"db": db, "band": lab, "n": k, "deaths": dd,
                          "mortality_pct": round(100 * dd / k, 1) if k else np.nan})
    m = x.isna()
    k = int(m.sum())
    dd = int(sub.outcome_hosp[m].sum())
    band_rows.append({"db": db, "band": "no endoscopy time recorded", "n": k,
                      "deaths": dd,
                      "mortality_pct": round(100 * dd / k, 1) if k else np.nan})
    band_rows.append({"db": db, "band": "__TOTAL__", "n": len(sub),
                      "deaths": int(sub.outcome_hosp.sum()),
                      "mortality_pct": round(100 * sub.outcome_hosp.mean(), 1)})
pd.DataFrame(band_rows).to_csv(D + r"\时段死亡率_v5.csv", index=False,
                               encoding="utf-8-sig")
print(pd.DataFrame(band_rows).to_string(index=False))
print("saved")

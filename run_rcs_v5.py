# -*- coding: utf-8 -*-
"""Restricted cubic spline of mortality against time to endoscopy, v5.

Both spline panels are supplementary material.  The high-risk panel is no
longer a main figure: with 29 and 39 deaths the two databases produce
opposite shapes and very wide confidence bands, and a main figure should not
rest on a fit that thin.  The two populations are shown side by side in a
single supplementary figure so that the reader can compare them directly.

The p value for non-linearity is printed as "p < 0.001" when it falls below
0.001, never as "p = 0.000".
"""
import warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import statsmodels.api as sm
from patsy import dmatrix, build_design_matrices
import ccw_v5_lib as L

D = L.D
plt.rcParams["font.family"] = "DejaVu Sans"
THR = 12


def pfmt(p):
    if not np.isfinite(p):
        return "not estimable"
    if p < 0.001:
        return "< 0.001"
    return f"= {p:.3f}"


def fit_rcs(df, label, ax, colour, covs, cont_cols, bin_cols):
    d = df.dropna(subset=["t_h", "y"]).copy()
    for c in cont_cols:
        d[c] = pd.to_numeric(d[c], errors="coerce")
        d[c] = d[c].fillna(d[c].median())
    for c in bin_cols:
        d[c] = pd.to_numeric(d[c], errors="coerce").fillna(0)
    knots = np.quantile(d.t_h, [0.10, 0.50, 0.90])
    formula = ("cr(t_h, knots=%s) + %s" % (list(np.round(knots, 3)),
                                            " + ".join(covs)))
    X = dmatrix(formula, d, return_type="dataframe")
    model = sm.GLM(d.y.values, X, family=sm.families.Binomial()).fit()
    lo_t = max(0.0, float(np.quantile(d.t_h, 0.01)))
    hi_t = float(np.quantile(d.t_h, 0.99))
    grid = np.linspace(lo_t, hi_t, 400)
    nd = pd.DataFrame({"t_h": grid})
    for c in cont_cols:
        nd[c] = d[c].median()
    for c in bin_cols:
        nd[c] = 0
    Xg = pd.DataFrame(build_design_matrices([X.design_info], nd)[0],
                      columns=X.columns)
    pred = model.get_prediction(Xg)
    mu = pred.predicted_mean
    ci = pred.conf_int()
    ax.plot(grid, mu * 100, color=colour, lw=1.8)
    ax.fill_between(grid, ci[:, 0] * 100, ci[:, 1] * 100, color=colour,
                    alpha=0.18, lw=0)
    ax.axvline(6, color="#b03030", ls="--", lw=1.0)
    ax.set_xlabel("Time from ICU admission to endoscopy (hours)", fontsize=9)
    ax.set_ylabel("Adjusted in-hospital mortality (%)", fontsize=9)
    ax.set_title(label, fontsize=9.5, fontweight="bold", loc="left")
    ax.set_xlim(lo_t, hi_t)
    ax.set_ylim(0, min(100, np.nanmax(ci[:, 1]) * 100 * 1.05))
    for s in ["top", "right"]:
        ax.spines[s].set_visible(False)
    terms = [c for c in X.columns if c.startswith("cr(")]
    pnl = np.nan
    if len(terms) >= 2:
        R = np.zeros((len(terms) - 1, X.shape[1]))
        for i, t in enumerate(terms[1:]):
            R[i, list(X.columns).index(t)] = 1
        pnl = float(model.wald_test(R, scalar=True).pvalue)
    ax.text(0.98, 0.95, f"n = {len(d)}, deaths = {int(d.y.sum())}\n"
            f"p for nonlinearity {pfmt(pnl)}", transform=ax.transAxes,
            ha="right", va="top", fontsize=8.5)
    return {"label": label, "n": len(d), "deaths": int(d.y.sum()),
            "p_nonlinearity": pnl}


def timestamped(d):
    """Patients whose endoscopy time is known to the minute."""
    if "icd_class" in d.columns:
        d = d[d.icd_class == "timestamp"].copy()
    return d[d.egd_min.notna() & (d.egd_min >= 0) & (d.egd_min <= 1440)].copy()


COV = {"eICU": (L.load_eicu,
                ["mgbs", "age_num", "apachescore", "cirrhosis", "chf"],
                ["mgbs", "age_num", "apachescore"], ["cirrhosis", "chf"]),
       "MIMIC-IV": (L.load_mimic,
                    ["mgbs", "age", "cirrhosis", "chf"],
                    ["mgbs", "age"], ["cirrhosis", "chf"])}

out = []
fig, axes = plt.subplots(2, 2, figsize=(11.0, 8.0))
for row, (pop, colour, restrict) in enumerate([
        ("all patients with a timestamped endoscopy within 24 h", "#1f4e79", False),
        (f"high risk (mGBS >= {THR})", "#1a7f37", True)]):
    for col, db in enumerate(["eICU", "MIMIC-IV"]):
        loader, covs, cont_cols, bin_cols = COV[db]
        d = loader()
        if restrict:
            d = L.apply_exposure_rule(d[d.mgbs.notna() & (d.mgbs >= THR)],
                                      ambiguous="standard")
        d = timestamped(d)
        d["t_h"] = d.egd_min / 60.0
        d["y"] = d.outcome_hosp
        r = fit_rcs(d, f"{db}: {pop}", axes[row][col], colour,
                    covs, cont_cols, bin_cols)
        r["db"] = db
        r["population"] = "high risk" if restrict else "all"
        out.append(r)
fig.suptitle("Figure S2. Adjusted in-hospital mortality by time to endoscopy",
             fontsize=11, fontweight="bold", y=0.995)
fig.tight_layout(rect=[0, 0, 1, 0.97])
fig.savefig(D + r"\FigS2_RCS_v5.png", dpi=300)
plt.close(fig)

pd.DataFrame(out).to_csv(D + r"\RCS_v5.csv", index=False, encoding="utf-8-sig")
print(pd.DataFrame(out).to_string(index=False))
print("saved")

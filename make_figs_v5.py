# -*- coding: utf-8 -*-
"""Figures for the v5 manuscript.

Figure 1  cohort selection, with the time-zero eligibility exclusion
          (endoscopy before ICU admission) reported for both databases.
Figure 2  forest plot of the primary analysis, the alternative estimators,
          the exposure-ascertainment rules, the sensitivity analyses and the
          exploratory subgroups.
Figure 3  Love plot of covariate balance.
Figure 4  secondary clinical outcomes and early resuscitation process
          measures.  The restricted cubic splines are supplementary material
          (Figure S2): with 29 and 39 deaths in the high-risk strata the two
          databases produce opposite shapes and very wide confidence bands.

The primary weighting scheme is entropy balancing on the prespecified
covariate set (L.PRIMARY_EICU / L.PRIMARY_MIMIC).  Every panel that reports
a balance diagnostic therefore also reports the primary specification, so
that the residual imbalance of the primary analysis is visible rather than
hidden behind the specification that happens to look best.
"""
import warnings
warnings.filterwarnings("ignore")
from decimal import Decimal, ROUND_HALF_UP
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import ccw_v5_lib as L

D = L.D
plt.rcParams["font.family"] = "DejaVu Sans"
THR = 12


def r2(x):
    """Round half up, so that 0.965 prints as 0.97 everywhere."""
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "NA"
    return str(Decimal(repr(float(x))).quantize(Decimal("0.01"),
                                                rounding=ROUND_HALF_UP))


# ------------------------------------------------------------------ Figure 1
def funnel(ax, title, steps, note):
    """steps: list of (main_text, excl_text or None).  Only true selection
    steps appear as boxes; descriptive counts go into `note`."""
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.text(0.5, 0.995, title, ha="center", va="top", fontsize=10.0,
            fontweight="bold")
    n = len(steps)
    top, bot = 0.93, 0.16
    step = (top - bot) / n
    h = step * 0.62
    ys = [top - step * i - h / 2 for i in range(n)]
    mx, mw = 0.33, 0.60
    ex, ew = 0.83, 0.30
    for i, (main, excl) in enumerate(steps):
        y = ys[i]
        ax.add_patch(FancyBboxPatch((mx - mw / 2, y - h / 2), mw, h,
                                    boxstyle="round,pad=0.006,rounding_size=0.010",
                                    fc="#eef2f7", ec="#33475b", lw=0.9))
        ax.text(mx, y, main, ha="center", va="center", fontsize=7.4,
                color="#1a1a1a", linespacing=1.4)
        if excl:
            ax.add_patch(FancyBboxPatch((ex - ew / 2, y - h / 2), ew, h,
                                        boxstyle="round,pad=0.006,rounding_size=0.010",
                                        fc="#fdf3e7", ec="#b07a2a", lw=0.9))
            ax.text(ex, y, excl, ha="center", va="center", fontsize=7.6,
                    color="#1a1a1a", linespacing=1.4)
            ax.add_patch(FancyArrowPatch((ex - ew / 2, y), (mx + mw / 2, y),
                                         arrowstyle="-|>", mutation_scale=8,
                                         lw=0.8, color="#b07a2a"))
        if i < n - 1:
            ax.add_patch(FancyArrowPatch((mx, y - h / 2), (mx, ys[i + 1] + h / 2),
                                         arrowstyle="-|>", mutation_scale=9,
                                         lw=0.9, color="#33475b"))
    ax.text(0.5, 0.055, note, ha="center", va="center", fontsize=7.8,
            color="#333333", linespacing=1.5,
            bbox=dict(boxstyle="round,pad=0.35", fc="#f7f7f7", ec="#cccccc",
                      lw=0.7))


# eICU counts.  The eICU analysis table was built after the exclusion of
# stays with endoscopy recorded before ICU admission, so that step is
# reconstructed from the cohort-building SQL rather than from the table.
E_PRE_ICU = 14
de = L.load_eicu()
e_total = len(de) + E_PRE_ICU
e_pre = E_PRE_ICU
de2 = de
e_mgbs = int(de2.mgbs.notna().sum())
e_high = int((de2.mgbs >= THR).sum())

# MIMIC-IV counts
dm = L.load_mimic()
m_total = len(dm)
m_pre = int(dm.pre_icu_egd.astype(bool).sum())
dm2 = dm[~dm.pre_icu_egd.astype(bool)]
m_mgbs = int(dm2.mgbs.notna().sum())
m_high = int((dm2.mgbs >= THR).sum())
mh = L.apply_exposure_rule(dm2[dm2.mgbs.notna() & (dm2.mgbs >= THR)],
                           ambiguous="standard")
m_ts = int((mh.icd_class == "timestamp").sum())
m_6 = int(((mh.icd_class == "timestamp") & (mh.egd_min <= 360)).sum())
m_24 = int(((mh.icd_class == "timestamp") & (mh.egd_min <= 1440)).sum())
m_de = int((mh.icd_class == "definitely_early").sum())
m_dl = int((mh.icd_class == "definitely_late").sum())
m_am = int((mh.icd_class == "ambiguous").sum())
m_dhosp = int(mh.death_hosp.sum())
m_d28 = int(mh.death_28d.sum())

eh = de2[de2.mgbs.notna() & (de2.mgbs >= THR)]
e_6 = int(((eh.first_egd >= 0) & (eh.first_egd <= 360)).sum())
e_24 = int(((eh.first_egd >= 0) & (eh.first_egd <= 1440)).sum())
e_dhosp = int(eh.death.sum())

fig, axes = plt.subplots(1, 2, figsize=(12.4, 6.2))
funnel(axes[0], "A. eICU Collaborative Research Database (primary cohort)", [
    (f"Intensive care unit stays with a diagnosis of\nacute upper gastrointestinal bleeding\n(n = {e_total})", None),
    (f"Eligible at time zero\n(n = {e_total - e_pre})",
     f"Excluded (n = {e_pre})\nendoscopy recorded before\nICU admission"),
    (f"Modified Glasgow-Blatchford score computable\n(n = {e_mgbs})",
     f"Excluded (n = {e_total - e_pre - e_mgbs})\nmissing score component"),
    (f"High risk: modified Glasgow-Blatchford score ≥ 12\n(n = {e_high})  —  primary cohort",
     f"Excluded (n = {e_mgbs - e_high})\nscore < 12"),
], f"Within the primary cohort (n = {e_high}): endoscopy recorded during the stay in "
   f"{int(eh.first_egd.notna().sum())} patients\n(within 6 h in {e_6}; within 24 h in {e_24}); "
   f"{e_dhosp} in-hospital deaths.")
funnel(axes[1], "B. MIMIC-IV (independent validation cohort)", [
    (f"First intensive care unit stay of hospitalisations with\na diagnosis of acute upper gastrointestinal bleeding\n(n = {m_total})", None),
    (f"Eligible at time zero\n(n = {m_total - m_pre})",
     f"Excluded (n = {m_pre})\nendoscopy dated before\nICU admission"),
    (f"Modified Glasgow-Blatchford score computable\n(n = {m_mgbs})",
     f"Excluded (n = {m_total - m_pre - m_mgbs})\nmissing score component"),
    (f"High risk: modified Glasgow-Blatchford score ≥ 12\n(n = {m_high})  —  primary cohort",
     f"Excluded (n = {m_mgbs - m_high})\nscore < 12"),
], f"Within the primary cohort (n = {m_high}): endoscopy with a minute-level timestamp in {m_ts} patients\n"
   f"(within 6 h in {m_6}; within 24 h in {m_24}); a further {m_de} certainly within 6 h, {m_dl} certainly after 6 h\n"
   f"and {m_am} indeterminate by procedure date; {m_dhosp} in-hospital deaths, {m_d28} deaths by day 28.")
fig.suptitle("Figure 1. Cohort selection in the two databases",
             fontsize=11.5, fontweight="bold", y=0.995)
fig.tight_layout(rect=[0, 0, 1, 0.97])
fig.savefig(D + r"\Fig1_纳排流程图_v5.png", dpi=300)
plt.close(fig)

# ------------------------------------------------------------------ Figure 2
prim = pd.read_csv(D + r"\CCW主分析_v5.csv")
sens = pd.read_csv(D + r"\敏感性分析_v5.csv")
sub = pd.read_csv(D + r"\亚组分析_v5.csv")
meta = pd.read_csv(D + r"\双库Meta_v5.csv")
mice = pd.read_csv(D + r"\多重插补_v5.csv")


def pick(df, **kw):
    m = df.copy()
    for k, v in kw.items():
        m = m[m[k] == v]
    return m


rows = [("S", "Primary analysis", None, None, None, None)]
for db, lab in [("eICU", "eICU, in-hospital mortality"),
                ("MIMIC", "MIMIC-IV, in-hospital mortality")]:
    q = pick(prim, db=db, thr=THR, variant="strategy", outcome="outcome_hosp",
             method="primary", ambiguous="standard")
    if len(q):
        q = q.iloc[0]
        rows.append(("R", lab, q.RR, q.RR_lo, q.RR_hi, q.n_urgent))
for oc, lab in [("outcome_28d", "MIMIC-IV, 28-day mortality"),
                ("outcome_30d", "MIMIC-IV, 30-day mortality")]:
    q = pick(prim, db="MIMIC", thr=THR, variant="strategy", outcome=oc,
             method="primary", ambiguous="standard")
    if len(q):
        q = q.iloc[0]
        rows.append(("R", lab, q.RR, q.RR_lo, q.RR_hi, q.n_urgent))
if len(meta):
    r = meta.iloc[0]
    rows.append(("R", "Pooled, in-hospital mortality (fixed effect)",
                 r.FE_RR, r.FE_lo, r.FE_hi, None))

rows.append(("S", "Alternative estimators", None, None, None, None))
for meth, lab in [("ipcw_primary", "IPCW, prespecified set"),
                  ("ipcw_reduced", "IPCW, reduced set"),
                  ("ipcw_full", "IPCW, full set"),
                  ("entropy", "Entropy balancing, reduced set"),
                  ("aipw", "Doubly robust")]:
    for db in ["eICU", "MIMIC"]:
        q = pick(prim, db=db, thr=THR, variant="strategy",
                 outcome="outcome_hosp", method=meth, ambiguous="standard")
        if len(q):
            q = q.iloc[0]
            rows.append(("R", f"{db}: {lab}", q.RR, q.RR_lo, q.RR_hi,
                         q.n_urgent))

rows.append(("S", "Exposure ascertainment (MIMIC-IV)", None, None, None, None))
for rule, lab in [("standard", "Date indeterminate: no endoscopy"),
                  ("urgent", "Date indeterminate: imputed early"),
                  ("exclude", "Date indeterminate: excluded")]:
    q = pick(prim, db="MIMIC", thr=THR, variant="strategy",
             outcome="outcome_hosp", method="primary", ambiguous=rule)
    if len(q):
        q = q.iloc[0]
        rows.append(("R", f"MIMIC: {lab}", q.RR, q.RR_lo, q.RR_hi, q.n_urgent))

rows.append(("S", "Post-baseline exclusion (MIMIC-IV)", None, None, None,
             None))
icd = pd.read_csv(D + r"\ICD编码排除敏感性_v6.csv")
for coh, lab in [("timestamp or no endoscopy record",
                  "MIMIC: exclude all ICD-code-only endoscopy (n = 724)"),
                 ("timestamp only",
                  "MIMIC: timestamped endoscopy only (n = 183)")]:
    q = icd[(icd.cohort == coh) & (icd.outcome == "outcome_hosp") &
            (icd.method == "entropy balancing")]
    if len(q):
        q = q.iloc[0]
        rows.append(("R", lab, q.RR, q.RR_lo, q.RR_hi, q.n_urgent))

rows.append(("S", "Exploratory variant", None, None, None, None))
for db in ["eICU", "MIMIC"]:
    q = pick(prim, db=db, thr=THR, variant="strict",
             outcome="outcome_hosp", method="primary", ambiguous="standard")
    if len(q):
        q = q.iloc[0]
        rows.append(("R", f"{db}: comparator 6-24 h", q.RR, q.RR_lo, q.RR_hi,
                     q.n_urgent))

rows.append(("S", "Sensitivity analyses (in-hospital mortality)", None, None,
             None, None))
for vn, lab in [("truncate at 99th percentile", "Weight truncation, 99th pct"),
                ("truncate at 95th percentile", "Weight truncation, 95th pct"),
                ("exclude albumin, lactate and INR", "Drop albumin/lactate/INR"),
                ("no missingness indicators", "No missingness indicators"),
                ("deaths within the grace period attributed to both arms",
                 "Both-arm grace-period deaths"),
                ("principal diagnosis only", "Principal diagnosis only"),
                ("first ICU stay of the hospitalisation", "First ICU stay"),
                ("hospitals reporting >=5 endoscopy stays",
                 "Hospitals reporting endoscopy")]:
    for db in ["eICU", "MIMIC"]:
        q = sens[(sens.db == db) & (sens.variant_name == vn) &
                 (sens.outcome == "outcome_hosp")]
        if len(q):
            q = q.iloc[0]
            rows.append(("R", f"{db}: {lab}", q.RR, q.RR_lo, q.RR_hi, None))
for db in ["eICU", "MIMIC"]:
    q = mice[mice.db == db]
    if len(q):
        q = q.iloc[0]
        rows.append(("R", f"{db}: Multiple imputation (m = 5)", q.RR, q.RR_lo,
                     q.RR_hi, None))

rows.append(("S", "Exploratory subgroups", None, None, None, None))
for sg in ["Variceal bleeding", "Non-variceal bleeding", "Cirrhosis",
           "INR > 1.5", "Systolic BP < 90 mmHg"]:
    for db in ["eICU", "MIMIC"]:
        q = sub[(sub.db == db) & (sub.subgroup == sg)]
        if len(q) and not pd.isna(q.iloc[0].RR):
            q = q.iloc[0]
            rows.append(("R", f"{db}: {sg}", q.RR, q.RR_lo, q.RR_hi,
                         q.get("n_urgent", None)))

nrow = len(rows)
fig, ax = plt.subplots(figsize=(13.4, 0.32 * nrow + 2.2))
fig.subplots_adjust(left=0.350, right=0.795,
                    top=1.0 - 1.05 / (0.32 * nrow + 2.2),
                    bottom=1.15 / (0.32 * nrow + 2.2))
ys = [nrow - i for i in range(nrow)]
ax.set_xscale("log")
ax.set_xlim(0.15, 4.5)
ax.set_ylim(ys[-1] - 1.7, ys[0] + 1.6)
ax.set_yticks([])
fig.canvas.draw()
ft = fig.transFigure
X_N, X_LAB, X_HEAD, X_RR = 0.066, 0.330, 0.330, 0.815


def yfig_of(yv):
    px = ax.transData.transform((1.0, yv))[1]
    return fig.transFigure.inverted().transform((0.0, px))[1]


for yv, (kind, lab, rr, lo, hi, nn) in zip(ys, rows):
    yfig = yfig_of(yv)
    if kind == "S":
        ax.text(X_HEAD, yfig, lab, transform=ft, fontsize=9.0,
                fontweight="bold", color="#33475b", va="center", ha="left")
        continue
    col = "#1a7f37" if (lo > 1 or hi < 1) else "#1f4e79"
    ax.plot([lo, hi], [yv, yv], color=col, lw=1.6, solid_capstyle="butt", zorder=2)
    ax.plot(rr, yv, "s", color=col, ms=5.6, zorder=3)
    ax.text(X_LAB, yfig, lab, transform=ft, fontsize=8.3, va="center",
            ha="right")
    ax.text(X_N, yfig, "" if nn is None or pd.isna(nn) else f"{int(nn)}",
            transform=ft, fontsize=8.1, va="center", ha="right",
            color="#444444")
    ax.text(X_RR, yfig, f"{r2(rr)} ({r2(lo)}–{r2(hi)})", transform=ft,
            fontsize=8.3, va="center", ha="left")
ytop = yfig_of(ys[0] + 0.9)
ax.text(X_N, ytop, "n urgent", transform=ft, fontsize=8.3,
        fontweight="bold", ha="right", va="center")
ax.text(X_RR, ytop, "Risk ratio (95% CI)", transform=ft, fontsize=8.3,
        fontweight="bold", ha="left", va="center")
ax.axvline(1.0, color="#b03030", ls="--", lw=1.0, zorder=1)
ax.set_xticks([0.25, 0.5, 1.0, 2.0, 4.0])
ax.set_xticklabels(["0.25", "0.5", "1", "2", "4"])
ax.minorticks_off()
ax.set_xlabel("Risk ratio for mortality (endoscopy within 6 h vs not within 6 h)",
              fontsize=9.0)
for s in ["top", "right", "left"]:
    ax.spines[s].set_visible(False)
ax.text(0.55, ys[-1] - 1.15, "← favours urgent endoscopy", fontsize=8.2,
        color="#1a7f37", ha="center", va="center")
ax.text(2.2, ys[-1] - 1.15, "favours no urgent endoscopy →", fontsize=8.2,
        color="#b03030", ha="center", va="center")
fig.suptitle("Figure 2. Effect of urgent endoscopy on mortality",
             fontsize=11.5, fontweight="bold", x=0.066, ha="left", y=0.995)
fig.savefig(D + r"\Fig2_森林图_v5.png", dpi=300,
            bbox_inches="tight", pad_inches=0.15)
plt.close(fig)

# ------------------------------------------------------------------ Figure 3
LAB = {
    "age_num": "Age", "age": "Age", "bun": "Blood urea nitrogen",
    "hgb": "Haemoglobin", "min_sbp": "Lowest systolic blood pressure",
    "max_hr": "Highest heart rate", "creatinine": "Creatinine",
    "inr": "International normalised ratio", "platelets": "Platelet count",
    "albumin": "Albumin", "lactate": "Lactate", "gcs": "Glasgow Coma Scale",
    "apachescore": "APACHE IV score", "vasopressor": "Vasopressor use",
    "inv_mv": "Invasive mechanical ventilation", "cirrhosis": "Cirrhosis",
    "chf": "Congestive heart failure", "diabetes": "Diabetes mellitus",
    "variceal": "Variceal bleeding",
}


def nice(col):
    if col in LAB:
        return LAB[col]
    if col.startswith("miss_"):
        return "Missing: " + LAB.get(col[5:], col[5:])
    for pre, name in [("gender_", "Sex: "), ("eth5_", "Ethnicity: "),
                      ("race5_", "Ethnicity: "), ("unittype_", "ICU type: ")]:
        if col.startswith(pre):
            v = col.replace(pre, "")
            if pre == "gender_" and v == "M":
                v = "Male"
            if pre == "gender_" and v == "F":
                v = "Female"
            return name + v
    return col


def wmean(x, w):
    return np.average(x, weights=w)


def wvar(x, w):
    m = wmean(x, w)
    return np.average((x - m) ** 2, weights=w)


def smd(x1, w1, x0, w0):
    den = np.sqrt((wvar(x1, w1) + wvar(x0, w0)) / 2)
    return 0.0 if den == 0 else (wmean(x1, w1) - wmean(x0, w0)) / den


fig, axes = plt.subplots(1, 2, figsize=(12.6, 7.4))
out_rows = []
for ax, (db, loader, cont, cats, prim_cols) in zip(axes, [
        ("eICU", L.load_eicu, L.EICU_CONT, L.EICU_CATS, L.PRIMARY_EICU),
        ("MIMIC-IV", L.load_mimic, L.MIMIC_CONT, L.MIMIC_CATS, L.PRIMARY_MIMIC)]):
    d = loader()
    sub_ = L.apply_exposure_rule(d[d.mgbs.notna() & (d.mgbs >= THR)],
                                 ambiguous="standard")
    long = L.build_ccw(sub_, variant="strategy", outcome="outcome_hosp")
    w, X = L.make_design(long, cont, cats)
    res = {}
    for name, kw in [("primary", dict(method="entropy", entropy_cols=prim_cols,
                                      return_weights=True)),
                     ("ipcw_prim", dict(method="ipcw", ipcw_cols=prim_cols,
                                        return_weights=True))]:
        e = L.effects(long, cont, cats, **kw)
        res[name] = e["weights"] if e is not None else None
    ui = (w.arm.values == "urgent") & (w.censored.values == 0)
    us = (w.arm.values == "standard") & (w.censored.values == 0)
    names, s_un, s_pri, s_ipw = [], [], [], []
    for col in X.columns:
        x = X[col].values.astype(float)
        names.append(nice(col))
        s_un.append(abs(smd(x[ui], np.ones(ui.sum()), x[us], np.ones(us.sum()))))
        for lst, key in [(s_pri, "primary"), (s_ipw, "ipcw_prim")]:
            if res[key] is None:
                lst.append(np.nan)
                continue
            iu, wu = res[key]["urgent"]
            is_, ws = res[key]["standard"]
            lst.append(abs(smd(x[iu], wu, x[is_], ws)))
        out_rows.append({"db": db, "covariate": nice(col),
                         "in_primary_set": int(col in prim_cols),
                         "smd_unweighted": round(s_un[-1], 3),
                         "smd_entropy_primary": round(s_pri[-1], 3),
                         "smd_ipcw_primary_set": round(s_ipw[-1], 3)})
    order = np.argsort(np.array(s_un))
    names = [names[i] for i in order]
    s_un = [s_un[i] for i in order]
    s_pri = [s_pri[i] for i in order]
    s_ipw = [s_ipw[i] for i in order]
    yy = np.arange(len(names))
    ax.plot(s_un, yy, "o", color="#c0392b", ms=5.0, label="Before weighting")
    ax.plot(s_ipw, yy, "o", color="#7f8c8d", ms=5.0,
            label="IPCW, prespecified set")
    ax.plot(s_pri, yy, "o", color="#1a7f37", ms=5.6,
            label="Entropy balancing (primary)")
    ax.axvline(0.1, color="#666666", ls="--", lw=1.0)
    ax.set_yticks(yy)
    ax.set_yticklabels(names, fontsize=7.8)
    ax.set_xlabel("Absolute standardised mean difference", fontsize=8.8)
    ax.set_xlim(-0.02, max(max(s_un), 0.4) * 1.12)
    ax.set_title(db, fontsize=10, fontweight="bold", loc="left")
    for s in ["top", "right"]:
        ax.spines[s].set_visible(False)
axes[0].legend(loc="lower right", fontsize=8.0, frameon=False)
fig.suptitle("Figure 3. Covariate balance between emulated strategies",
             fontsize=11, fontweight="bold", y=0.995)
fig.tight_layout(rect=[0, 0, 1, 0.97])
fig.savefig(D + r"\Fig3_Love图_v5.png", dpi=300)
plt.close(fig)

sm = pd.DataFrame(out_rows)
sm.to_csv(D + r"\SMD平衡性表_v5.csv", index=False, encoding="utf-8-sig")
for db in sm.db.unique():
    q = sm[sm.db == db]
    print(db, "| max unweighted", q.smd_unweighted.max(),
          "| entropy primary", q.smd_entropy_primary.max(),
          "| IPCW prespecified set", q.smd_ipcw_primary_set.max())

# ------------------------------------------------------------------ Figure 4
sec = pd.read_csv(D + r"\次要结局_v5.csv")


def f2(v):
    """Two-decimal label that never prints a negative zero."""
    s = f"{v:.2f}"
    return "0.00" if s in ("-0.00", "-0") else s


def panel(ax, items, scale, xlabel, title, unit=""):
    """items: list of (db, outcome column, label)."""
    got = []
    for db, oc, lab in items:
        q = sec[(sec.db == db) & (sec.outcome == oc)]
        if not len(q):
            continue
        q = q.iloc[0]
        got.append((lab, q.RD * scale, q.RD_lo * scale, q.RD_hi * scale,
                    q.risk_urgent * scale, q.risk_standard * scale))
    if not got:
        ax.axis("off")
        return
    yy = np.arange(len(got))[::-1]
    for y, (lab, est, lo, hi, a, b) in zip(yy, got):
        col = "#1a7f37" if (lo > 0 or hi < 0) else "#1f4e79"
        ax.plot([lo, hi], [y, y], color=col, lw=1.8, solid_capstyle="butt")
        ax.plot(est, y, "s", color=col, ms=6.0)
        ax.text(1.03, y, f"{f2(est)} ({f2(lo)} to {f2(hi)}){unit}",
                transform=ax.get_yaxis_transform(), fontsize=8.2,
                va="center", ha="left")
    ax.axvline(0.0, color="#b03030", ls="--", lw=1.0)
    ax.set_yticks(yy)
    ax.set_yticklabels([g[0] for g in got], fontsize=8.4)
    ax.set_xlabel(xlabel, fontsize=8.8)
    ax.set_title(title, fontsize=9.6, fontweight="bold", loc="left")
    for s in ["top", "right", "left"]:
        ax.spines[s].set_visible(False)
    lo = min(g[2] for g in got)
    hi = max(g[3] for g in got)
    pad = (hi - lo) * 0.35 or 1.0
    ax.set_xlim(lo - pad, hi + pad)
    ax.set_ylim(-0.7, len(got) - 0.3)


fig, axes = plt.subplots(2, 2, figsize=(12.2, 6.6))
panel(axes[0][0],
      [("MIMIC", "icu_free_days_28", "Days alive and out of intensive care"),
       ("MIMIC", "vent_free_days_28", "Days free of invasive ventilation"),
       ("MIMIC", "vaso_free_days_28", "Days free of vasopressors")],
      1.0, "Weighted difference, days (urgent minus comparator)",
      "A. MIMIC-IV: organ support at 28 days", " d")
panel(axes[0][1],
      [("MIMIC", "ppi_24h", "Proton pump inhibitor within 24 h"),
       ("MIMIC", "octreotide_24h", "Octreotide within 24 h"),
       ("MIMIC", "endo_haemostasis", "Endoscopic haemostasis"),
       ("MIMIC", "surgery_haemostasis", "Surgery for haemostasis")],
      100.0, "Weighted risk difference, percentage points",
      "B. MIMIC-IV: haemostatic treatment within 24 h", " pp")
panel(axes[1][0],
      [("eICU", "prbc_units_24h", "eICU"),
       ("MIMIC", "prbc_units_24h", "MIMIC-IV")],
      1.0, "Weighted difference, units (urgent minus comparator)",
      "C. Red cells transfused within 24 h", " units")
panel(axes[1][1],
      [("eICU", "ppi_24h", "Proton pump inhibitor within 24 h"),
       ("eICU", "laparotomy", "Exploratory laparotomy")],
      100.0, "Weighted risk difference, percentage points",
      "D. eICU: treatment within 24 h", " pp")
fig.suptitle("Figure 4. Secondary clinical outcomes and early resuscitation "
             "process measures", fontsize=11.5, fontweight="bold", y=0.995)
fig.tight_layout(rect=[0, 0, 1, 0.96])
fig.savefig(D + r"\Fig4_次要结局_v5.png", dpi=300)
plt.close(fig)
print("saved")

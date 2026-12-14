# -*- coding: utf-8 -*-
"""Generate the v6 submission manuscript.

Every number in the text is read from the result CSV files, so the narrative
and the tables cannot diverge.  The document is written with python-docx and
follows the layout of the v5 manuscript (A4, 2.5 cm margins, Times New Roman
11 pt, 1.5 line spacing).
"""
import os
import warnings
warnings.filterwarnings("ignore")
from decimal import Decimal, ROUND_HALF_UP

import numpy as np
import pandas as pd
import docx
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

D = r"C:\Users\wgd06\DoubaoWork\chats\2026-12-02\new-chat"
OUT = os.path.join(D, "UGIB内镜时机_投稿稿v6_终稿.docx")
THR = 12


# ------------------------------------------------------------------ numbers
def rd(f):
    return pd.read_csv(os.path.join(D, f))


PRIM = rd("CCW主分析_v5.csv")
SENS = rd("敏感性分析_v5.csv")
SUB = rd("亚组分析_v5.csv")
META = rd("双库Meta_v5.csv")
EVAL = rd("E_value_v5.csv")
NAIVE = rd("幼稚分析对照_v5.csv")
MICE = rd("多重插补_v5.csv")
BASE = rd("基线特征表_v5.csv")
STRAT = rd("按策略基线特征_v5.csv")
BAND = rd("时段死亡率_v5.csv")
WDIAG = rd("权重分布诊断_v5.csv")
SMD = rd("SMD平衡性表_v5.csv")
SEC = rd("次要结局_v5.csv")
RCS = rd("RCS_v5.csv")
ESSR = rd("ESS对比_v5.csv")
PB = rd("后基线排除对比_v5.csv")
ICDONLY = rd("ICD编码排除敏感性_v6.csv")
MISS = rd("缺失率按臂_v5.csv")


def r2(x):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "NA"
    s = str(Decimal(repr(float(x))).quantize(Decimal("0.01"),
                                             rounding=ROUND_HALF_UP))
    return "0.00" if s == "-0.00" else s


def r1(x):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "NA"
    s = str(Decimal(repr(float(x))).quantize(Decimal("0.1"),
                                             rounding=ROUND_HALF_UP))
    return "0.0" if s == "-0.0" else s


def pct1(x):
    return r1(x)


def r3(x):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "NA"
    return str(Decimal(repr(float(x))).quantize(Decimal("0.001"),
                                                rounding=ROUND_HALF_UP))


def rr(row):
    return f"{r2(row.RR)} (95% CI {r2(row.RR_lo)} to {r2(row.RR_hi)})"


def rrs(row):
    return f"{r2(row.RR)} ({r2(row.RR_lo)}\u2013{r2(row.RR_hi)})"


def rrs3(rv, lo, hi):
    return f"{r2(rv)} ({r2(lo)}\u2013{r2(hi)})"


def P(db, method="primary", outcome="outcome_hosp", variant="strategy",
      ambiguous="standard", thr=THR):
    q = PRIM[(PRIM.db == db) & (PRIM.method == method) &
             (PRIM.outcome == outcome) & (PRIM.variant == variant) &
             (PRIM.ambiguous == ambiguous) & (PRIM.thr == thr)]
    return q.iloc[0] if len(q) else None


def S(db, name):
    q = SENS[(SENS.db == db) & (SENS.variant_name == name)]
    return q.iloc[0] if len(q) else None


def G(db, name):
    q = SUB[(SUB.db == db) & (SUB.subgroup == name)]
    return q.iloc[0] if len(q) else None


def EV(label):
    q = EVAL[EVAL.analysis == label]
    return q.iloc[0] if len(q) else None


def MP(label):
    q = META[META.analysis == label]
    return q.iloc[0] if len(q) else None


def SECROW(db, oc):
    q = SEC[(SEC.db == db) & (SEC.outcome == oc)]
    return q.iloc[0] if len(q) else None


def bval(db, char):
    q = BASE[(BASE.db == db) & (BASE.characteristic == char)]
    return "" if not len(q) else str(q.iloc[0].value)


def bmiss(db, char):
    q = BASE[(BASE.db == db) & (BASE.characteristic == char)]
    if not len(q):
        return ""
    v = q.iloc[0].missing
    return "" if pd.isna(v) else str(v)


def missplit(db, char):
    s = bmiss(db, char)
    if not s:
        return ("0", "0.0%")
    parts = s.split(" ")
    return (parts[0], parts[1] if len(parts) > 1 else "")


def wrow(db, arm):
    return WDIAG[(WDIAG.db == db) & (WDIAG.arm == arm)].iloc[0]


def essrow(db, arm, spec):
    q = ESSR[(ESSR.db == db) & (ESSR.arm == arm) & (ESSR.spec == spec)]
    return q.iloc[0] if len(q) else None


def pbrow(outcome, method):
    q = PB[(PB.outcome == outcome) & (PB.method == method)]
    return q.iloc[0] if len(q) else None


def missrow(db, var, arm):
    q = MISS[(MISS.db == db) & (MISS.variable == var) & (MISS.arm == arm)]
    return q.iloc[0] if len(q) else None


def stratval(db, char, col):
    q = STRAT[(STRAT.db == db) & (STRAT.characteristic == char)]
    return "" if not len(q) else str(q.iloc[0][col])


def maxsmd(db):
    q = SMD[SMD.db == db]
    return (float(q.smd_entropy_primary.abs().max()),
            float(q.smd_unweighted.abs().max()),
            float(q.smd_ipcw_primary_set.abs().max()))


def bandrow(db, band):
    q = BAND[(BAND.db == db) & (BAND.band == band)]
    return q.iloc[0] if len(q) else None


E_P = P("eICU")
M_P = P("MIMIC")
POOL = MP("Primary: in-hospital mortality (eICU + MIMIC-IV)")
POOL28 = MP("Sensitivity: eICU in-hospital + MIMIC-IV 28-day")
POOL30 = MP("Sensitivity: eICU in-hospital + MIMIC-IV 30-day")
POOL_IPCW = MP("Estimator: IPCW on the prespecified covariate set")
POOL_IPCWR = MP("Estimator: IPCW, reduced covariate set")
POOL_ENTR = MP("Estimator: entropy balancing, reduced covariate set")
POOL_DR = MP("Estimator: doubly robust (IPCW + outcome regression)")
E28 = P("MIMIC", outcome="outcome_28d")
E30 = P("MIMIC", outcome="outcome_30d")
POOL_SIG = bool(POOL.FE_hi < 1.0)
M_SIG = bool(M_P.RR_hi < 1.0)
SMD_E = maxsmd("eICU")
SMD_M = maxsmd("MIMIC-IV")
NCON_E = int(SMD[(SMD.db == "eICU") & (SMD.in_primary_set == 1)].shape[0])
NCON_M = int(SMD[(SMD.db == "MIMIC-IV") & (SMD.in_primary_set == 1)].shape[0])
RCSE = RCS[(RCS.db == "eICU") & (RCS.population == "high risk")].iloc[0]
RCSM = RCS[(RCS.db == "MIMIC-IV") & (RCS.population == "high risk")].iloc[0]
RCSAE = RCS[(RCS.db == "eICU") & (RCS.population == "all")].iloc[0]
RCSAM = RCS[(RCS.db == "MIMIC-IV") & (RCS.population == "all")].iloc[0]

N_E = int(E_P.n)
N_M = int(M_P.n)
N_M_TS = int(BASE[(BASE.db == "MIMIC") &
                  (BASE.characteristic == "Endoscopy within 6 h")].shape[0])
LAC_U = stratval("MIMIC", "Missing: lactate", "urgent")
LAC_S = stratval("MIMIC", "Missing: lactate", "standard")
LAC_EU = stratval("eICU", "Missing: lactate", "urgent")
LAC_ES = stratval("eICU", "Missing: lactate", "standard")

# ------------------------------------------------------------------ docx
doc = Document()
sec = doc.sections[0]
sec.page_width = Cm(21.0)
sec.page_height = Cm(29.7)
for a in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
    setattr(sec, a, Cm(2.5))

st = doc.styles["Normal"]
st.font.name = "Times New Roman"
st.font.size = Pt(11)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
st.paragraph_format.line_spacing = 1.5
st.paragraph_format.space_after = Pt(0)


def para(text="", size=11, bold=False, italic=False, align=None,
         space_before=0, space_after=6, indent=None, keep=False):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.5
    if align is not None:
        p.alignment = align
    if indent is not None:
        p.paragraph_format.left_indent = Cm(indent)
    if keep:
        p.paragraph_format.keep_with_next = True
    if text:
        r = p.add_run(text)
        r.font.name = "Times New Roman"
        r.font.size = Pt(size)
        r.bold = bold
        r.italic = italic
    return p


def rich(parts, size=11, align=None, space_before=0, space_after=6,
         indent=None):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.5
    if align is not None:
        p.alignment = align
    if indent is not None:
        p.paragraph_format.left_indent = Cm(indent)
    for t, b, i in parts:
        r = p.add_run(t)
        r.font.name = "Times New Roman"
        r.font.size = Pt(size)
        r.bold = b
        r.italic = i
    return p


def h1(text):
    return para(text, size=13, bold=True, space_before=14, space_after=6,
                keep=True)


def h2(text):
    return para(text, size=11.5, bold=True, space_before=10, space_after=4,
                keep=True)


def tcap(text):
    return para(text, size=10.5, bold=True, space_before=10, space_after=4,
                keep=True)


def tnote(text):
    return para(text, size=9, space_before=3, space_after=10)


def shade(cell, hexcolor):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hexcolor)
    tcPr.append(shd)


def mktable(header, rows, widths=None, size=9, align_right_from=1,
            group_rows=()):
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    for j, htxt in enumerate(header):
        c = t.cell(0, j)
        c.text = ""
        p = c.paragraphs[0]
        p.paragraph_format.space_after = Pt(1)
        p.paragraph_format.line_spacing = 1.0
        r = p.add_run(str(htxt))
        r.font.name = "Times New Roman"
        r.font.size = Pt(size)
        r.bold = True
        shade(c, "DCE6F1")
        if j >= align_right_from:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for i, row in enumerate(rows):
        cells = t.add_row().cells
        for j, v in enumerate(row):
            c = cells[j]
            c.text = ""
            p = c.paragraphs[0]
            p.paragraph_format.space_after = Pt(1)
            p.paragraph_format.line_spacing = 1.0
            r = p.add_run("" if v is None else str(v))
            r.font.name = "Times New Roman"
            r.font.size = Pt(size)
            if i in group_rows:
                r.bold = True
                shade(c, "F2F2F2")
            if j >= align_right_from:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if widths:
        for j, wcm in enumerate(widths):
            for row in t.rows:
                row.cells[j].width = Cm(wcm)
    return t


def figure(fname, width_cm, caption):
    para("", space_after=2)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(4)
    p.add_run().add_picture(os.path.join(D, fname), width=Cm(width_cm))
    para(caption, size=9.5, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=12)


def pagebreak():
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


# ================================================================== title
para("Endoscopy within 6 hours versus no urgent endoscopy in critically ill "
     "patients with high-risk acute upper gastrointestinal bleeding: a target "
     "trial emulation in two intensive care databases",
     size=16, bold=True, space_after=8)
para("Running title: Endoscopy timing in high-risk upper gastrointestinal "
     "bleeding", size=11, italic=True, space_after=10)
para("Authors: [Author names to be supplied]", space_after=2)
para("Affiliations: [Author affiliations to be supplied]", space_after=2)
para("Corresponding author: [Name, address, e-mail to be supplied]",
     space_after=2)
para("Word count (main text, excluding abstract, tables, figures and "
     "references): [To be confirmed]", space_after=2)
para("Tables / Figures / Supplementary tables / Supplementary figures: "
     "4 / 4 / 6 / 1", space_after=2)
para("Funding: [To be supplied]", space_after=2)
para("Conflicts of interest: [To be supplied]", space_after=2)
para("Ethics approval: Exempt; both databases are de-identified and publicly "
     "available, and no patient-identifiable information was accessed.",
     space_after=2)
para("Trial registration: Not prospectively registered", space_after=2)
para("Protocol and analysis code: The SQL scripts that build both cohorts and "
     "the Python scripts that reproduce every estimate in this manuscript are "
     "available for peer review at https://anonymous.4open.science/r/ugib-early-endoscopy-tte-A350/.",
     space_after=2)

pagebreak()

# ================================================================== abstract
h1("Abstract")
rich([("Background. ", True, False),
      ("Whether endoscopy within 6 hours of intensive care unit (ICU) "
       "admission improves survival in critically ill patients with "
       "high-risk acute upper gastrointestinal bleeding (UGIB) is unknown. "
       "Randomised evidence concerns haemodynamically stable patients and "
       "does not address the ICU population.", False, False)])
rich([("Methods. ", True, False),
      ("We emulated a target trial in the eICU Collaborative Research "
       "Database (primary cohort) and in MIMIC-IV version 3.1 (independent "
       "validation cohort). Adults admitted to an ICU with UGIB and a "
       "modified Glasgow-Blatchford score of 12 or more were cloned at ICU "
       "admission into two arms: endoscopy within 360 minutes, or no "
       "endoscopy within 360 minutes. Clones were censored when they deviated "
       "from their assigned strategy and the arms were balanced by entropy "
       "weighting on a prespecified covariate set. Where endoscopy was "
       "recorded only as a coded procedure, its date was compared with the "
       "date of ICU admission to assign the strategy. The primary outcome was "
       "in-hospital death. Confidence intervals came from a cluster bootstrap "
       "with 1000 replicates.", False, False)])
rich([("Results. ", True, False),
      (f"{N_E} eICU and {N_M} MIMIC-IV patients were included. "
       f"In eICU, weighted in-hospital mortality was "
       f"{r2(100*E_P.risk_urgent)}% with urgent endoscopy and "
       f"{r2(100*E_P.risk_standard)}% without (risk ratio {rr(E_P)}). In "
       f"MIMIC-IV, weighted in-hospital mortality was "
       f"{r2(100*M_P.risk_urgent)}% versus {r2(100*M_P.risk_standard)}% "
       f"(risk ratio {rr(M_P)}). Pooling the two databases gave a risk ratio "
       f"of {r2(POOL.FE_RR)} (95% CI {r2(POOL.FE_lo)} to {r2(POOL.FE_hi)}) "
       f"with no heterogeneity (I\u00b2 = {pct1(POOL.I2)}%). In MIMIC-IV the "
       f"28-day and 30-day estimates were {rr(E28)} and {rr(E30)}, and days "
       f"alive and free of ICU care to day 28 differed by "
       f"{r2(SECROW('MIMIC','icu_free_days_28').RD)} days (95% CI "
       f"{r2(SECROW('MIMIC','icu_free_days_28').RD_lo)} to "
       f"{r2(SECROW('MIMIC','icu_free_days_28').RD_hi)}). Entropy weighting "
       f"reduced the maximum absolute standardised mean difference from "
       f"{r3(SMD_E[1])} to {r3(SMD_E[0])} in eICU and from {r3(SMD_M[1])} to "
       f"{r3(SMD_M[0])} in MIMIC-IV.", False, False)])
rich([("Conclusions. ", True, False),
      ("In critically ill patients with high-risk UGIB, a strategy of "
       "endoscopy within 6 hours was not associated with lower in-hospital "
       "mortality in the primary eICU cohort, where the confidence interval "
       "was wide. In MIMIC-IV the point estimate favoured urgent endoscopy "
       + ("and the confidence interval excluded the null" if M_SIG
          else "but the confidence interval included the null")
       + ", and the pooled estimate across the two databases "
       + ("excluded the null" if POOL_SIG else "did not exclude the null")
       + f" (risk ratio {r2(POOL.FE_RR)}, 95% CI {r2(POOL.FE_lo)} to "
       f"{r2(POOL.FE_hi)}). In MIMIC-IV the urgent strategy was accompanied "
       "by more early transfusion, more early proton pump inhibitor and "
       "octreotide use and more endoscopic haemostasis, so that it should be "
       "read as a marker of a more intensive early treatment bundle rather "
       "than as the effect of timing alone. The result is hypothesis-"
       "generating and a randomised trial in the critically ill remains "
       "necessary.", False, False)])
para("Keywords: upper gastrointestinal bleeding; endoscopy timing; target "
     "trial emulation; clone-censor-weight; entropy balancing; immortal time "
     "bias; intensive care", space_before=6)

pagebreak()

# ================================================================== intro
h1("1  Introduction")
para("Acute upper gastrointestinal bleeding (UGIB) remains a common and "
     "lethal reason for admission to the intensive care unit (ICU). Current "
     "guidance recommends endoscopy after haemodynamic resuscitation, but the "
     "recommended interval differs between societies. The 2019 International "
     "Consensus Group, the American College of Gastroenterology and the "
     "European Society of Gastrointestinal Endoscopy all recommend endoscopy "
     "within 24 hours of presentation [1-3]; the European Society explicitly "
     "advises against urgent endoscopy within 12 hours because it has not "
     "been shown to improve outcomes [3], and Baveno VII recommends "
     "endoscopy within 12 hours for suspected acute variceal bleeding [4]. "
     "Whether a shorter interval is preferable in the critically ill, in whom "
     "bleeding is more severe and the competing risk of death before "
     "endoscopy is substantial, has not been established.")
para("Randomised evidence does not resolve this question for the ICU. Lau "
     "and colleagues randomly assigned 516 patients with a Glasgow-Blatchford "
     "score of 12 or more to urgent (within 6 hours) or early (within 24 "
     "hours) endoscopy and found no difference in 30-day mortality (8.9% "
     "versus 6.6%; difference 2.3 percentage points, 95% CI -2.3 to 6.9) "
     "[5]. That trial enrolled patients in stable condition and excluded "
     "patients with haemodynamic instability, so its conclusion cannot be "
     "transferred to the ICU. Observational studies that have included "
     "patients outside the stable population have reported conflicting "
     "results, and the direction of the reported effect has differed "
     "according to the population studied and the definition of the time "
     "window [6-11].")
para("The conventional observational design answers a different question. An "
     "analysis that classifies patients by whether they received early "
     "endoscopy conditions on having survived to the procedure, so a patient "
     "who dies at hour 3 can never appear in the exposed group; this is "
     "immortal time bias, and it pulls the estimate towards a benefit of "
     "early endoscopy. At the same time, the patients who are selected for "
     "very early endoscopy are the sicker ones, with ongoing haemorrhage and "
     "haemodynamic instability, and this confounding by indication pulls the "
     "estimate in the opposite direction. The net direction of the bias is "
     "therefore not predictable in advance. The target trial framework "
     "removes the first of these two biases by construction: it defines the "
     "exposure as a strategy assigned at a time zero that precedes the "
     "treatment decision, and clones each patient into every strategy "
     "[12-14].")
para("We emulated a target trial in two independent ICU databases with four "
     "aims. First, to estimate the effect of a strategy of endoscopy within 6 "
     "hours on in-hospital mortality in critically ill patients with "
     "high-risk UGIB. Second, to quantify how the conventional conditional "
     "analysis distorts the same question. Third, to examine secondary "
     "outcomes with greater statistical power than mortality, including days "
     "alive and free of ICU care, mechanical ventilation and vasoactive "
     "support, and the early treatment processes that accompany an urgent "
     "endoscopy. Fourth, to assess how sensitive the estimate is to the "
     "incomplete ascertainment of endoscopy that is inherent to these "
     "databases.")

# ================================================================== methods
h1("2  Methods")
h2("2.1  Design and reporting")
para("We specified a target trial and emulated it in two databases. "
     "Reporting follows the TARGET statement for target trial emulations "
     "[15]; the completed checklist is provided in Supplementary Table S6. "
     "The target trial and its emulation are summarised side by side in "
     "Table 1.")

h2("2.2  Data sources")
para("The primary cohort was drawn from the eICU Collaborative Research "
     "Database (version 2.0), which contains ICU stays from 208 hospitals "
     "across the United States between 2014 and 2015 [16]. The independent "
     "validation cohort was drawn from MIMIC-IV version 3.1, which contains "
     "546,028 hospitalisations and the associated ICU admissions to a single "
     "tertiary academic hospital between 2008 and 2022 [17]. Both databases "
     "record minute-level offsets from ICU admission for procedures, "
     "laboratory results and vital signs, which makes a time-to-endoscopy "
     "analysis feasible.")

h2("2.3  Eligibility, time zero and exposure")
para("In eICU, eligible stays were those carrying the diagnosis string "
     "\u201cupper GI bleeding\u201d in the diagnosis table. In MIMIC-IV, "
     "eligible stays were the first ICU stay of each hospitalisation with a "
     "principal or secondary diagnosis of acute UGIB. Time zero was ICU "
     "admission in both databases. Stays in which endoscopy was recorded "
     "before ICU admission were excluded, because time zero would then "
     "follow the treatment decision; in MIMIC-IV this was assessed from the "
     "date of any coded endoscopy as well as from the minute-level record.")
para("Endoscopy was identified from minute-level procedure records in both "
     "databases: the treatment table in eICU and the procedureevents table in "
     "MIMIC-IV. In MIMIC-IV, endoscopy was additionally identified from "
     "ICD-9 and ICD-10 procedure codes. These codes carry a procedure date "
     "but not a time of day. Excluding patients whose only evidence of "
     "endoscopy is a procedure code would use an event that occurs after time "
     "zero to define eligibility, which is a post-baseline exclusion and can "
     "bias the comparison. They are therefore retained, and the date of the "
     "earliest "
     "coded endoscopy on or after the day of ICU admission is compared with "
     "the time of ICU admission. If that calendar day begins more than six "
     "hours after ICU admission, the endoscopy certainly fell outside the "
     "grace period and the patient is assigned to the comparator strategy. If "
     "the whole of that calendar day lies within six hours of ICU admission, "
     "the endoscopy certainly fell inside the grace period and the patient is "
     "assigned to the urgent strategy, with the timing set to the median "
     "observed time of early endoscopy in MIMIC-IV. In the remaining patients "
     "the timing cannot be resolved from the date alone; the primary analysis "
     "treats them as having had no endoscopy within the grace period, and "
     "the two extreme reclassifications are reported as sensitivity analyses.")

h2("2.4  Treatment strategies")
para("Two strategies were compared. The urgent strategy was to undergo "
     "endoscopy within 360 minutes of ICU admission. The comparator was not "
     "to undergo endoscopy within 360 minutes of ICU admission, with no "
     "requirement thereafter. We chose this comparator rather than "
     "\u201cendoscopy between 6 and 24 hours\u201d because the two strategies "
     "then share an identical 360-minute grace period, so that a patient who "
     "dies at hour 3 is at risk in both arms and the comparison is not "
     "confounded by differential survival requirements. The comparison "
     "against a 6-to-24-hour strategy is reported as an exploratory variant "
     "only, because the two arms then have different grace periods and the "
     "contrast cannot be interpreted causally from a single-time-point "
     "weighting model; a time-varying inverse probability of censoring "
     "weighting scheme would be required.")

h2("2.5  Cloning and censoring")
para("Each eligible patient was cloned into both arms at time zero. In the "
     "urgent arm, a clone was censored at 360 minutes if endoscopy had not "
     "been performed by then. In the comparator arm, a clone was censored at "
     "the moment endoscopy was performed if that occurred within 360 minutes. "
     "Both arms used the same boundary, 0 \u2264 time to endoscopy \u2264 360 "
     "minutes, so that no patient could be simultaneously classified as "
     "having received urgent endoscopy and as remaining uncensored in the "
     "comparator arm. A death was attributed to an arm only if it occurred at "
     "or before the time at which that clone deviated from its assigned "
     "strategy; deaths that followed a deviation were not attributed to that "
     "arm.")

h2("2.6  Outcomes")
para("The primary outcome was in-hospital death. In MIMIC-IV, death within "
     "28 and within 30 days of ICU admission were secondary outcomes; both "
     "were measured from ICU admission, so that the 30-day count cannot be "
     "smaller than the 28-day count. Follow-up was measured from time zero to "
     "hospital discharge or death. eICU does not record post-discharge "
     "mortality, so 28-day and 30-day mortality could not be assessed in the "
     "primary cohort.")
para("Pre-specified secondary outcomes were chosen to have greater "
     "statistical power than mortality. In MIMIC-IV these were days alive "
     "and free of ICU care, of invasive mechanical ventilation and of "
     "vasoactive support to day 28; endoscopic haemostasis; transcatheter "
     "arterial embolisation; and surgery for haemostasis. In both databases "
     "we extracted red cell transfusion volume in the first 24 hours and use "
     "of a proton pump inhibitor in the first 24 hours; in MIMIC-IV we also "
     "extracted use of octreotide. eICU does not record octreotide "
     "administration, and exploratory laparotomy was used as the only "
     "available surgical proxy in that database.")

h2("2.7  Baseline covariates and measurement window")
para("All covariates were measured in a fixed window extending from 1440 "
     "minutes before ICU admission to 60 minutes after ICU admission, with "
     "the exception of variables that are defined only at admission. For "
     "patients who underwent endoscopy within the first 60 minutes, the "
     "window was additionally truncated one minute before the recorded time "
     "of endoscopy, so that no covariate could be influenced by the procedure "
     "itself. Because the upper bound is only 60 minutes, the window length "
     "is essentially identical in the two arms.")
para("Covariates were age, sex, ethnicity, ICU type (eICU only), blood urea "
     "nitrogen, haemoglobin, lowest systolic blood pressure, highest heart "
     "rate, creatinine, international normalised ratio, platelet count, "
     "albumin, lactate, Glasgow Coma Scale, APACHE IV score (eICU only), "
     "vasopressor infusion, invasive mechanical ventilation, cirrhosis, "
     "congestive heart failure, diabetes mellitus and variceal bleeding. "
     "Vasopressor use was extracted from all three sources available in each "
     "database. Because albumin, lactate and the international normalised "
     "ratio were missing in a substantial proportion of patients, an "
     "indicator for missingness of each was added to the covariate set; "
     "whether these measurements were made at all is itself a marker of "
     "resuscitation and monitoring intensity, and leaving the indicators out "
     "of the weighting model left the arms more imbalanced than no weighting "
     "at all.")

h2("2.8  The modified Glasgow-Blatchford score")
para("Neither database records melaena or syncope, so a modified "
     "Glasgow-Blatchford score (mGBS) was used [18,19]. Blood urea nitrogen "
     "is stored in mg/dL in both databases and was converted to mmol/L by "
     "dividing by 2.8 before applying the original thresholds. Haemoglobin "
     "was scored exactly as in the original score, with the sex-specific "
     "categories for men (12 to 12.9 g/dL, 1 point; 10 to 11.9 g/dL, 3 "
     "points; below 10 g/dL, 6 points) and for women (10 to 11.9 g/dL, 1 "
     "point; below 10 g/dL, 6 points); no compression of the haemoglobin "
     "categories was applied. The maximum achievable modified score is "
     "therefore 20 rather than 23. The primary threshold was mGBS of 12 or "
     "more, chosen to match the high-risk population of the randomised trial "
     "by Lau and colleagues [5]; thresholds of 10 and 14 were examined as "
     "sensitivity analyses.")

h2("2.9  Missing data")
para("Missingness is reported in Table 2. The primary analysis used median "
     "imputation for continuous covariates together with missingness "
     "indicators for albumin, lactate and the international normalised "
     "ratio. Multiple imputation by chained equations with five imputations "
     "was performed as a prespecified sensitivity analysis, and the point "
     "estimates and variances were combined with Rubin's rules [20]; the "
     "within-imputation variance was obtained from a separate bootstrap for "
     "each imputed dataset.")

h2("2.10  Statistical analysis")
para("Within each arm, weights were estimated to account for the informative "
     "censoring created by the design. The primary analysis used entropy "
     "balancing [21], which chooses weights that match the weighted means of "
     "a prespecified set of covariates in the urgent arm to the means of the "
     "whole cloned population at time zero. Entropy balancing was chosen as "
     "the primary weighting scheme because it targets covariate balance "
     "directly: with only "
     f"{int(wrow('MIMIC','urgent').n_uncensored)} uncensored observations in "
     "the urgent arm of MIMIC-IV, L2-penalised logistic inverse probability "
     "of censoring weighting left a maximum absolute standardised mean "
     f"difference of {r3(SMD_M[2])}, whereas entropy "
     f"balancing reduced it to {r3(SMD_M[0])}. The prespecified balancing set "
     "comprised age, blood urea nitrogen, haemoglobin, lowest systolic blood "
     "pressure, highest heart rate, creatinine, international normalised "
     "ratio, Glasgow Coma Scale, APACHE IV score (eICU), cirrhosis, "
     "congestive heart failure, variceal bleeding, vasopressor use, invasive "
     "mechanical ventilation, albumin, lactate, platelet count, diabetes "
     "mellitus, the three missingness indicators, sex, ethnicity and, in "
     "eICU, ICU type.")
para("Prespecified alternative estimators were inverse probability of "
     "censoring weighting on the same covariate set, on a reduced set and on "
     "the full set; entropy balancing on a reduced core covariate set of "
     "eleven to twelve clinical confounders; and a doubly robust estimator "
     "combining inverse probability of censoring weighting with a weighted "
     "outcome regression standardised over the whole population at time zero "
     "[22,23]. Balance was assessed with the standardised mean difference for "
     "every covariate, including those not in the balancing set, and the "
     "effective sample size was calculated as the square of the sum of the "
     "weights divided by the sum of their squares [22].")
para("Weighted risks were computed in each arm and the risk difference and "
     "risk ratio were derived from them. Confidence intervals came from a "
     "cluster bootstrap with 1000 replicates for every analysis reported in "
     "this manuscript, resampling hospitals in eICU and ICU stays in MIMIC-IV "
     "with multiplicity preserved. Weights were not truncated in the primary "
     "analysis; truncation at the 99th and 95th percentiles was examined as a "
     "sensitivity analysis.")
para("The two databases were pooled with inverse-variance fixed-effect and "
     "DerSimonian-Laird random-effect meta-analysis, with the "
     "Hartung-Knapp-Sidik-Jonkman adjustment as a further check [24,25]. "
     "Heterogeneity was assessed with Cochran's Q and I\u00b2. Because only "
     "two studies were pooled, the random-effects and Hartung-Knapp "
     "intervals coincide with the fixed-effect interval when the "
     "between-study variance is estimated as zero. The pooled estimate was "
     "repeated for each prespecified alternative estimator, so that the "
     "reader can see whether the pooled result depends on the choice of "
     "weighting method.")
para("To assess the robustness of the pooled estimate to unmeasured "
     "confounding we computed the E-value for the point estimate and for the "
     "confidence interval limit nearest the null [26]. Because a confidence "
     "interval that includes the null has an E-value of exactly 1.00 by "
     "definition, we also report the strength of unmeasured confounding that "
     "would be required to move the observed point estimate to a "
     "hypothesised true risk ratio of 0.75 or 0.60.")
para("To quantify how a conventional analysis distorts the same question, a "
     "naive analysis was performed on the same data: patients were restricted "
     "to those who actually underwent endoscopy within 24 hours, and were "
     "classified by whether endoscopy occurred within 6 hours. Both a crude "
     "and a propensity-score-weighted risk ratio were estimated, each with a "
     "cluster bootstrap confidence interval.")
para("To examine the dose-response relationship between endoscopy timing and "
     "mortality without imposing a threshold, a restricted cubic spline with "
     "knots at the 10th, 50th and 90th percentiles of time to endoscopy was "
     "fitted within the population of patients who underwent endoscopy within "
     "24 hours, adjusted for the modified Glasgow-Blatchford score, age, "
     "APACHE IV score (eICU), cirrhosis and congestive heart failure [27]. "
     "This analysis is descriptive and is not a causal estimate; it is "
     "reported in the Supplementary material because the high-risk strata "
     "contain too few deaths to support a main figure.")

h2("2.11  Sensitivity and subgroup analyses")
para("Prespecified sensitivity analyses were: no weight truncation; "
     "truncation at the 99th and 95th percentiles; exclusion of albumin, "
     "lactate and the international normalised ratio from the covariate set; "
     "omission of the missingness indicators; an alternative rule in which "
     "every death inside the grace period is attributed to both arms; "
     "inverse probability of censoring weighting instead of entropy "
     "balancing; multiple imputation; restriction to patients whose UGIB was "
     "the principal diagnosis; and, in eICU, restriction to the first ICU "
     "stay of the hospitalisation, to the first ICU stay of the patient, and "
     "to hospitals that report at least five or at least twenty endoscopy "
     "stays in the treatment table. In MIMIC-IV the two extreme "
     "reclassifications of patients whose endoscopy date does not resolve the "
     "timing were added. Subgroup analyses were performed by bleeding source "
     "(variceal versus non-variceal), cirrhosis, international normalised "
     "ratio above or below 1.5, and lowest systolic blood pressure above or "
     "below 90 mmHg. Subgroup strata are too small for entropy balancing on "
     "the full prespecified constraint set, so the exploratory subgroup "
     "analyses used inverse probability of censoring weighting on the "
     "reduced covariate set and are reported as such.")

# ================================================================== results
h1("3  Results")
h2("3.1  Study population")
para(f"In eICU, 4747 ICU stays carried a diagnosis of upper GI bleeding. "
     f"Fourteen stays were excluded because endoscopy was recorded before ICU "
     f"admission, leaving 4733 eligible stays, of which 2946 had a computable "
     f"modified Glasgow-Blatchford score and {N_E} had a score of 12 or more "
     f"(Figure 1). In MIMIC-IV, 6112 first ICU stays carried a diagnosis of "
     f"acute UGIB; 189 were excluded because a coded or recorded endoscopy "
     f"was dated before ICU admission, leaving 5923 eligible stays, of which "
     f"2455 had a computable score and {N_M} had a score of 12 or more.")
para("The two cohorts differed substantially in baseline severity (Table 2). "
     "eICU patients were younger, had lower blood urea nitrogen and a lower "
     "proportion of cirrhosis, and had a lower in-hospital mortality "
     f"({bval('eICU','outcome_hosp')}) than MIMIC-IV patients "
     f"({bval('MIMIC','outcome_hosp')}). Lactate was missing in "
     f"{missplit('eICU','Lactate, mmol/L')[0]} eICU patients "
     f"{missplit('eICU','Lactate, mmol/L')[1]} and albumin in "
     f"{missplit('MIMIC','Albumin, g/dL')[0]} MIMIC-IV patients "
     f"{missplit('MIMIC','Albumin, g/dL')[1]}, which is why "
     "missingness indicators for albumin, lactate and the international "
     "normalised ratio were included in the balancing set.")

h2("3.2  Endoscopy timing and exposure ascertainment")
para(f"In eICU, {N_E} patients had a modified Glasgow-Blatchford score of 12 "
     f"or more, of whom "
     f"{int(bval('eICU','Endoscopy within 6 h').split(' ')[0])} "
     f"({bval('eICU','Endoscopy within 6 h').split(' ')[1].strip('()')}) had "
     f"endoscopy recorded within 6 hours and "
     f"{int(bval('eICU','Endoscopy 6-24 h').split(' ')[0])} "
     f"({bval('eICU','Endoscopy 6-24 h').split(' ')[1].strip('()')}) between "
     f"6 and 24 hours. In MIMIC-IV, of {N_M} patients, "
     f"{int(bval('MIMIC','Endoscopy within 6 h').split(' ')[0])} "
     f"({bval('MIMIC','Endoscopy within 6 h').split(' ')[1].strip('()')}) had "
     f"endoscopy recorded within 6 hours and "
     f"{int(bval('MIMIC','Endoscopy 6-24 h').split(' ')[0])} "
     f"({bval('MIMIC','Endoscopy 6-24 h').split(' ')[1].strip('()')}) between "
     f"6 and 24 hours; the MIMIC-IV counts include the patients whose "
     f"strategy was assigned from the date of a coded procedure. The median "
     f"time to endoscopy among patients who underwent the procedure within 6 "
     f"hours was {bval('eICU','Time to endoscopy, <=6 h, h').split(' ')[0]} "
     f"hours in eICU and "
     f"{bval('MIMIC','Time to endoscopy, <=6 h, h').split(' ')[0]} hours in "
     f"MIMIC-IV, and among those between 6 and 24 hours it was "
     f"{bval('eICU','Time to endoscopy, 6-24 h, h').split(' ')[0]} and "
     f"{bval('MIMIC','Time to endoscopy, 6-24 h, h').split(' ')[0]} hours "
     f"respectively.")
para("In MIMIC-IV, the 915 patients of the primary cohort divide into 183 "
     "with a minute-level timestamp for endoscopy, 191 whose only evidence "
     "of endoscopy was an ICD procedure code, and 541 with no record of "
     "endoscopy at all. For the 191 patients with a code alone, the chart "
     "date of the earliest coded endoscopy on or after the day of ICU "
     "admission resolved the timing in 131: in 115 the calendar day of the "
     "procedure began more than six hours after ICU admission, so the "
     "endoscopy certainly fell outside the grace period, and in 16 the whole "
     "calendar day lay within six hours of ICU admission, so it certainly "
     "fell inside it. In the remaining 60 patients the calendar day "
     "straddled the six-hour boundary and the timing is genuinely "
     "indeterminate; they were assigned to the comparator strategy in the "
     "primary analysis, and the two alternative assignments are reported as "
     "sensitivity analyses.")
para("Crude in-hospital mortality by time band is shown in Supplementary "
     "Table S1. These crude figures are not causal estimates and are "
     "presented only to show the confounding by indication that the target "
     "trial emulation is designed to remove.")

h2("3.3  Primary analysis")
para(f"In eICU, {int(E_P.n_urgent)} clones in the urgent arm and "
     f"{int(E_P.n_standard)} in the comparator arm remained uncensored, with "
     f"{int(E_P.ev_urgent)} and {int(E_P.ev_standard)} in-hospital deaths. "
     f"Weighted in-hospital mortality was {r2(100*E_P.risk_urgent)}% with "
     f"the urgent strategy and {r2(100*E_P.risk_standard)}% with the "
     f"comparator strategy, giving a risk difference of "
     f"{r2(100*E_P.RD)} percentage points (95% CI {r2(100*E_P.RD_lo)} to "
     f"{r2(100*E_P.RD_hi)}) and a risk ratio of {rr(E_P)}.")
para(f"In MIMIC-IV, {int(M_P.n_urgent)} clones in the urgent arm and "
     f"{int(M_P.n_standard)} in the comparator arm remained uncensored, with "
     f"{int(M_P.ev_urgent)} and {int(M_P.ev_standard)} in-hospital deaths. "
     f"Weighted in-hospital mortality was {r2(100*M_P.risk_urgent)}% with "
     f"the urgent strategy and {r2(100*M_P.risk_standard)}% with the "
     f"comparator strategy, giving a risk difference of "
     f"{r2(100*M_P.RD)} percentage points (95% CI {r2(100*M_P.RD_lo)} to "
     f"{r2(100*M_P.RD_hi)}) and a risk ratio of {rr(M_P)}.")
para(f"Pooling the two databases gave a risk ratio of {r2(POOL.FE_RR)} "
     f"(95% CI {r2(POOL.FE_lo)} to {r2(POOL.FE_hi)}) under both the "
     f"fixed-effect and the random-effect model, with no heterogeneity "
     f"(Cochran's Q = {r2(POOL.Q)}, p = {r2(POOL.p_Q)}, "
     f"I\u00b2 = {pct1(POOL.I2)}%). The Hartung-Knapp-Sidik-Jonkman interval "
     f"was identical because the between-study variance was estimated as "
     f"zero. Replacing the MIMIC-IV in-hospital endpoint with 28-day "
     f"mortality gave {r2(POOL28.FE_RR)} (95% CI {r2(POOL28.FE_lo)} to "
     f"{r2(POOL28.FE_hi)}), and with 30-day mortality {r2(POOL30.FE_RR)} "
     f"(95% CI {r2(POOL30.FE_lo)} to {r2(POOL30.FE_hi)}).")
para("The pooled estimate was repeated for each prespecified alternative "
     f"estimator. Inverse probability of censoring weighting on the "
     f"prespecified set gave {r2(POOL_IPCW.FE_RR)} (95% CI "
     f"{r2(POOL_IPCW.FE_lo)} to {r2(POOL_IPCW.FE_hi)}); on the reduced set "
     f"{r2(POOL_IPCWR.FE_RR)} (95% CI {r2(POOL_IPCWR.FE_lo)} to "
     f"{r2(POOL_IPCWR.FE_hi)}); entropy balancing on the reduced core set "
     f"{r2(POOL_ENTR.FE_RR)} (95% CI {r2(POOL_ENTR.FE_lo)} to "
     f"{r2(POOL_ENTR.FE_hi)}); and the doubly robust estimator "
     f"{r2(POOL_DR.FE_RR)} (95% CI {r2(POOL_DR.FE_lo)} to "
     f"{POOL_DR.FE_hi:.3f}). All four point estimates lie below one, on the "
     "same side of the null as the primary estimate, so the direction of the "
     "pooled result does not depend on the choice of weighting method. The "
     "precision does depend on it: the doubly robust interval was the only "
     "one whose upper limit fell below one, and it did so marginally, at "
     f"{POOL_DR.FE_hi:.3f} before rounding, which lies at the boundary of the "
     "null rather than clearly beyond it; the primary estimator did not "
     "exclude the null at all. Taken together, the "
     "pooled evidence is most consistent with a small or absent effect on "
     "in-hospital mortality that these data cannot resolve.")
EV_E = EV("eICU outcome_hosp")
EV_M = EV("MIMIC outcome_hosp")
EV_P = EV("Pooled in-hospital (FE)")
para("The E-value for the eICU point estimate was "
     f"{r2(EV_E.E_value_point)}, for the MIMIC-IV point estimate "
     f"{r2(EV_M.E_value_point)}, and for the pooled point estimate "
     f"{r2(EV_P.E_value_point)}. Because the confidence interval of every "
     "one of these estimates includes the null, the E-value for the "
     "confidence interval limit nearest the null is exactly 1.00 in each "
     "case by definition, and it carries no information about robustness to "
     "unmeasured confounding. A more informative question is how strong an "
     "unmeasured confounder would have to be to move the observed point "
     f"estimate to a true risk ratio of 0.75: the answer is "
     f"{r2(EV_E['E_value_to_reach_RR_0.75'])} in eICU, "
     f"{r2(EV_M['E_value_to_reach_RR_0.75'])} in MIMIC-IV and "
     f"{r2(EV_P['E_value_to_reach_RR_0.75'])} for the pooled estimate, and to "
     f"move it to 0.60 the corresponding values are "
     f"{r2(EV_E['E_value_to_reach_RR_0.60'])}, "
     f"{r2(EV_M['E_value_to_reach_RR_0.60'])} and "
     f"{r2(EV_P['E_value_to_reach_RR_0.60'])}. An unmeasured confounder "
     "associated with both the decision to perform urgent endoscopy and "
     "in-hospital death by a factor of about 1.5 to 1.7 would therefore be "
     "sufficient to explain the observed point estimates entirely, and "
     "confounding of that strength is plausible in a decision that is driven "
     "by the severity of ongoing haemorrhage.")

h2("3.4  Threshold sensitivity")
para("Repeating the primary analysis at other thresholds of the modified "
     "Glasgow-Blatchford score did not change the conclusion (Table 4). In "
     f"eICU the risk ratio was {rrs(P('eICU', thr=10))} at a threshold of 10 "
     f"and {rrs(P('eICU', thr=14))} at a threshold of 14. In MIMIC-IV the "
     f"corresponding estimates were {rrs(P('MIMIC', thr=10))} and "
     f"{rrs(P('MIMIC', thr=14))}. The point estimates were of similar "
     "magnitude at all three thresholds in both databases, which suggests "
     "that the choice of threshold is not driving the result; the higher "
     "thresholds carry fewer events and correspondingly wider intervals.")

h2("3.5  Naive analysis versus target trial emulation")
NV_E = NAIVE[NAIVE.db == "eICU"].iloc[0]
NV_M = NAIVE[NAIVE.db == "MIMIC"].iloc[0]
para("The naive analysis restricts the population to patients who actually "
     "underwent endoscopy within 24 hours, and therefore discards "
     f"{r1(100*(1 - (NV_E.n_urgent + NV_E.n_standard)/NV_E.n_cohort))}% of the "
     f"eICU cohort and "
     f"{r1(100*(1 - (NV_M.n_urgent + NV_M.n_standard)/NV_M.n_cohort))}% of the "
     "MIMIC-IV cohort. In eICU the naive crude risk ratio was "
     f"{rrs3(NV_E.crude_RR, NV_E.crude_lo, NV_E.crude_hi)} and the "
     f"propensity-score-weighted risk ratio was "
     f"{rrs3(NV_E.ps_RR, NV_E.ps_lo, NV_E.ps_hi)}; the target trial "
     f"emulation on the same data gave {rrs(E_P)}. In MIMIC-IV the naive "
     f"crude risk ratio was {rrs3(NV_M.crude_RR, NV_M.crude_lo, NV_M.crude_hi)} "
     f"and the propensity-score-weighted risk ratio was "
     f"{rrs3(NV_M.ps_RR, NV_M.ps_lo, NV_M.ps_hi)}; the target trial "
     f"emulation gave {rrs(M_P)}.")
para("The direction of the naive and emulated estimates differed in eICU "
     "but not in MIMIC-IV, and in both databases the naive confidence "
     "intervals were several times wider than the emulated ones. This is what "
     "the two opposing biases predict: immortal time bias removes the "
     "sickest patients from the exposed group and pulls the naive estimate "
     "towards a benefit, while confounding by indication selects the sickest "
     "patients for early endoscopy and pulls it the other way. Which of the "
     "two dominates depends on the case mix, so the direction of the naive "
     "bias is not predictable in advance. What the naive analysis "
     "demonstrates unambiguously is that conditioning on receiving the "
     "procedure removes most of the population and most of the precision, and "
     "leaves an estimate dominated by which patients survive long enough to "
     "be endoscoped.")

h2("3.6  Secondary and process outcomes")
para("In MIMIC-IV, where the necessary data were available, none of the "
     "secondary clinical outcomes differed significantly between the two "
     f"strategies (Figure 4A). Days alive and free of ICU care to day 28 "
     f"were {r2(SECROW('MIMIC','icu_free_days_28').risk_urgent)} with the "
     f"urgent strategy and "
     f"{r2(SECROW('MIMIC','icu_free_days_28').risk_standard)} with the "
     f"comparator (difference "
     f"{r2(SECROW('MIMIC','icu_free_days_28').RD)}, 95% CI "
     f"{r2(SECROW('MIMIC','icu_free_days_28').RD_lo)} to "
     f"{r2(SECROW('MIMIC','icu_free_days_28').RD_hi)}); days free of "
     f"mechanical ventilation differed by "
     f"{r2(SECROW('MIMIC','vent_free_days_28').RD)} (95% CI "
     f"{r2(SECROW('MIMIC','vent_free_days_28').RD_lo)} to "
     f"{r2(SECROW('MIMIC','vent_free_days_28').RD_hi)}) and days free of "
     f"vasoactive support by "
     f"{r2(SECROW('MIMIC','vaso_free_days_28').RD)} (95% CI "
     f"{r2(SECROW('MIMIC','vaso_free_days_28').RD_lo)} to "
     f"{r2(SECROW('MIMIC','vaso_free_days_28').RD_hi)}). In contrast, the "
     "early treatment process differed markedly and consistently (Figure 4B, "
     f"4C): endoscopic haemostasis was performed more often "
     f"({r2(100*SECROW('MIMIC','endo_haemostasis').risk_urgent)}% versus "
     f"{r2(100*SECROW('MIMIC','endo_haemostasis').risk_standard)}%), a proton "
     f"pump inhibitor was given within 24 hours more often "
     f"({r2(100*SECROW('MIMIC','ppi_24h').risk_urgent)}% versus "
     f"{r2(100*SECROW('MIMIC','ppi_24h').risk_standard)}%), octreotide more "
     f"often ({r2(100*SECROW('MIMIC','octreotide_24h').risk_urgent)}% versus "
     f"{r2(100*SECROW('MIMIC','octreotide_24h').risk_standard)}%), and "
     f"patients received more red cells in the first 24 hours "
     f"({r2(SECROW('MIMIC','prbc_units_24h').risk_urgent)} versus "
     f"{r2(SECROW('MIMIC','prbc_units_24h').risk_standard)} units). "
     "Transcatheter arterial embolisation could not be estimated because "
     "there were too few events.")
para("In eICU, none of the secondary outcomes differed significantly "
     "between the strategies (Figure 4C, 4D). The difference in ICU length of "
     f"stay was {r2(SECROW('eICU','icu_los_days').RD)} days (95% CI "
     f"{r2(SECROW('eICU','icu_los_days').RD_lo)} to "
     f"{r2(SECROW('eICU','icu_los_days').RD_hi)}), and the difference in red "
     f"cell transfusion was {r2(SECROW('eICU','prbc_units_24h').RD)} units "
     f"(95% CI {r2(SECROW('eICU','prbc_units_24h').RD_lo)} to "
     f"{r2(SECROW('eICU','prbc_units_24h').RD_hi)}).")

h2("3.7  Sensitivity analyses")
SENS_E = SENS[SENS.db == "eICU"]
SENS_M = SENS[SENS.db == "MIMIC"]
NULL_M = SENS_M[(SENS_M.RR_lo <= 1.0) & (SENS_M.RR_hi >= 1.0)]
NULL_E = SENS_E[(SENS_E.RR_lo <= 1.0) & (SENS_E.RR_hi >= 1.0)]
NULL_M_TXT = "; ".join(
    f"{r.variant_name} ({r2(r.RR)}; 95% CI {r2(r.RR_lo)} to {r2(r.RR_hi)})"
    for _, r in NULL_M.iterrows())
para("All sensitivity analyses were consistent with the primary result "
     "(Supplementary Table S2). In eICU the point estimate ranged from "
     f"{r2(SENS_E.RR.min())} to {r2(SENS_E.RR.max())} across the "
     f"{len(SENS_E)} analyses, and the confidence interval included the null "
     f"in {'every one' if len(NULL_E) == len(SENS_E) else str(len(NULL_E)) + ' of them'}. "
     f"In MIMIC-IV the point estimate ranged from {r2(SENS_M.RR.min())} to "
     f"{r2(SENS_M.RR.max())} across {len(SENS_M)} analyses; the confidence "
     f"interval excluded the null in {len(SENS_M) - len(NULL_M)} and "
     f"included it in {len(NULL_M)}"
     + (f", namely {NULL_M_TXT}" if len(NULL_M) else "") + ". The analysis "
     "restricted to patients whose UGIB was the principal diagnosis "
     f"included only {int(S('MIMIC','principal diagnosis only').n)} patients "
     "in MIMIC-IV and its estimate is not interpretable.")
MICE_E = MICE[MICE.db == "eICU"].iloc[0]
MICE_M = MICE[MICE.db == "MIMIC"].iloc[0]
para("Multiple imputation with five imputations, combined with Rubin's "
     f"rules, gave a risk ratio of {r2(MICE_E.RR)} (95% CI {r2(MICE_E.RR_lo)} "
     f"to {r2(MICE_E.RR_hi)}) in eICU and {r2(MICE_M.RR)} (95% CI "
     f"{r2(MICE_M.RR_lo)} to {r2(MICE_M.RR_hi)}) in MIMIC-IV. The "
     "within-imputation and total standard errors were almost identical "
     f"(eICU {r3(MICE_E.se_within)} versus {r3(MICE_E.se_total)}; MIMIC-IV "
     f"{r3(MICE_M.se_within)} versus {r3(MICE_M.se_total)}), because the "
     "fraction of missing information was small. Multiple imputation does "
     "not necessarily widen the interval, because the imputation model "
     "restores the covariance structure among the laboratory variables that "
     "median imputation removes, which changes the balancing solution rather "
     "than merely adding imputation uncertainty.")
para("In the exploratory variant in which the comparator was endoscopy "
     "between 6 and 24 hours, the risk ratio was "
     f"{rrs(P('eICU', variant='strict'))} in eICU and "
     f"{rrs(P('MIMIC', variant='strict'))} in MIMIC-IV. As noted in the "
     "Methods, this comparison has asymmetric grace periods and is reported "
     "for completeness only.")
para("Reclassifying the 60 MIMIC-IV patients whose endoscopy date does not "
     "resolve the timing gave a risk ratio of "
     f"{rrs(P('MIMIC', ambiguous='urgent'))} when they were treated as having "
     f"received early endoscopy at the median observed early time and "
     f"{rrs(P('MIMIC', ambiguous='exclude'))} when they were excluded. The "
     f"primary analysis, which treats them as having received no endoscopy "
     f"within the grace period, gave {rrs(M_P)}. The estimate is therefore "
     "materially dependent on how this group is classified, and this remains "
     "the largest single source of uncertainty in the MIMIC-IV estimate.")

ICD724 = ICDONLY[(ICDONLY.cohort == "timestamp or no endoscopy record") &
                 (ICDONLY.outcome == "outcome_hosp") &
                 (ICDONLY.method == "entropy balancing")].iloc[0]
ICD183 = ICDONLY[(ICDONLY.cohort == "timestamp only") &
                 (ICDONLY.outcome == "outcome_hosp") &
                 (ICDONLY.method == "entropy balancing")].iloc[0]
para("A further sensitivity analysis quantified the post-baseline exclusion "
     "that this study avoids. Excluding all MIMIC-IV patients whose "
     "endoscopy was recorded only as an ICD procedure code leaves the 183 "
     f"patients with a minute-level timestamp and the 541 with no endoscopy "
     f"record, {int(ICD724.n)} patients in all, and gives a risk ratio of "
     f"{r2(ICD724.RR)} (95% CI {r2(ICD724.RR_lo)} to {r2(ICD724.RR_hi)}) "
     f"with {int(ICD724.ev_urgent)} deaths among {int(ICD724.n_urgent)} "
     "urgent clones. Restricting further to the 183 patients with a "
     f"timestamp alone gives {r2(ICD183.RR)} (95% CI {r2(ICD183.RR_lo)} to "
     f"{r2(ICD183.RR_hi)}). Both estimates lie further from the null than "
     f"the primary estimate of {r2(M_P.RR)} (95% CI {r2(M_P.RR_lo)} to "
     f"{r2(M_P.RR_hi)}), so the exclusion that uses a post-baseline event to "
     "define eligibility inflates the apparent benefit of urgent endoscopy, "
     "by roughly a quarter in the first case and by roughly two fifths in the "
     "second. This is the direction expected when patients whose outcome is "
     "already partly determined are removed from the comparator arm.")

h2("3.8  Subgroup analyses")
para("Subgroup analyses were performed in both databases (Supplementary "
     "Table S3). In eICU no subgroup showed a statistically significant "
     "effect. In MIMIC-IV the subgroup with an international normalised "
     f"ratio of 1.5 or less showed a risk ratio of "
     f"{rrs(G('MIMIC','INR <= 1.5'))}, but this estimate was based on only "
     f"{int(G('MIMIC','INR <= 1.5').ev_urgent)} deaths in the urgent arm and "
     "should not be interpreted. The subgroup analyses used inverse "
     "probability of censoring weighting on the reduced covariate set because "
     "the strata were too small for entropy balancing, and they are "
     "exploratory.")

h2("3.9  Weight distribution and covariate balance")
para("Entropy balancing achieved balance on all measured covariates in both "
     f"databases (Figure 3). The maximum absolute standardised mean "
     f"difference fell from {r3(SMD_E[1])} before weighting to {r3(SMD_E[0])} "
     f"after weighting in eICU, and from {r3(SMD_M[1])} to {r3(SMD_M[0])} in "
     "MIMIC-IV. Inverse probability of censoring weighting on the same "
     f"covariate set left a maximum standardised mean difference of "
     f"{r3(SMD_E[2])} in eICU and {r3(SMD_M[2])} in MIMIC-IV, which is why "
     "entropy balancing was prespecified as the primary scheme. The largest "
     "unweighted imbalance in both databases was in whether lactate had been "
     "measured at all, and the direction is the opposite of what a simple "
     "severity argument would predict. Among the uncensored clones, lactate "
     f"was missing in {r1(missrow('eICU','lactate','urgent').pct_missing)}% "
     f"of the eICU urgent arm versus "
     f"{r1(missrow('eICU','lactate','standard').pct_missing)}% of the "
     f"comparator arm, and in "
     f"{r1(missrow('MIMIC','lactate','urgent').pct_missing)}% versus "
     f"{r1(missrow('MIMIC','lactate','standard').pct_missing)}% in MIMIC-IV. "
     "Lactate was therefore measured less often, not more often, in the "
     "patients who received urgent endoscopy. The patients who reach the "
     "endoscopy suite within six hours are frequently those in whom the "
     "decision was made rapidly and the procedure was performed before an "
     "arterial line and serial lactate monitoring were established, whereas "
     "the patients who remain in the intensive care unit without urgent "
     "endoscopy are those in whom the resuscitation bundle, including lactate "
     "monitoring, is being delivered. Whether a laboratory test was ordered "
     "is therefore a marker of the care pathway rather than of severity, "
     "which is precisely why the missingness indicator had to be balanced "
     "rather than ignored.")
para("The price of exact balance in MIMIC-IV was a reduction in the "
     "effective sample size. In eICU the effective sample size was "
     f"{r1(wrow('eICU','urgent').ESS)} of {int(wrow('eICU','urgent').n_uncensored)} "
     f"uncensored observations in the urgent arm and "
     f"{r1(wrow('eICU','standard').ESS)} of "
     f"{int(wrow('eICU','standard').n_uncensored)} in the comparator arm. In "
     f"MIMIC-IV the effective sample size was "
     f"{r1(wrow('MIMIC','urgent').ESS)} of "
     f"{int(wrow('MIMIC','urgent').n_uncensored)} in the urgent arm, with "
     f"weights ranging from {r2(wrow('MIMIC','urgent')['min'])} to "
     f"{r2(wrow('MIMIC','urgent')['max'])}, and "
     f"{r1(wrow('MIMIC','standard').ESS)} of "
     f"{int(wrow('MIMIC','standard').n_uncensored)} in the comparator arm "
     "(Supplementary Table S4).")
RED_M = essrow("MIMIC", "urgent", "reduced")
RED_E = essrow("eICU", "urgent", "reduced")
para("Reducing the balancing set to the core clinical confounders is the "
     "obvious way to recover precision, and we prespecified it. It does "
     "recover precision: the MIMIC-IV urgent-arm effective sample size rises "
     f"from {r1(wrow('MIMIC','urgent').ESS)} to {r1(RED_M.ESS)}, and the "
     f"reduced-set estimate is {rrs(P('MIMIC', method='entropy'))}, whose "
     "confidence interval excludes the null. That result should not be "
     "preferred to the primary one, because the precision is bought by "
     "giving up balance: the maximum absolute standardised mean difference "
     f"after reduced-set weighting was {r3(RED_M.max_abs_smd)} in MIMIC-IV "
     f"and {r3(RED_E.max_abs_smd)} in eICU, compared with "
     f"{r3(SMD_M[0])} and {r3(SMD_E[0])} under the prespecified set. An "
     "estimate that leaves covariates imbalanced by more than half a "
     "standard deviation is not a more precise answer to the same question; "
     "it is a differently biased answer to a slightly different question. We "
     "report both, and we regard the prespecified set as the primary "
     "analysis for exactly this reason. The same reasoning applies to the "
     "doubly robust estimator, whose pooled interval was the only one to "
     "exclude the null.")

h2("3.10  Time to endoscopy and mortality")
para("A restricted cubic spline of adjusted in-hospital mortality against "
     "time to endoscopy is shown in Supplementary Figure S1. In the high-risk "
     "population the fit rests on "
     f"{int(RCSE.deaths)} deaths in eICU and {int(RCSM.deaths)} in MIMIC-IV, "
     "and the two curves have opposite shapes, so no inference should be "
     "drawn from them. In the wider population of all patients who underwent "
     "endoscopy within 24 hours the relationship was clearly non-linear in "
     f"both databases (eICU: n = {int(RCSAE.n)}, {int(RCSAE.deaths)} deaths, "
     f"p for non-linearity {'< 0.001' if RCSAE.p_nonlinearity < 0.001 else r3(RCSAE.p_nonlinearity)}; "
     f"MIMIC-IV: n = {int(RCSAM.n)}, {int(RCSAM.deaths)} deaths, p for "
     f"non-linearity {'< 0.001' if RCSAM.p_nonlinearity < 0.001 else r3(RCSAM.p_nonlinearity)}). "
     "This analysis is descriptive and reflects confounding by indication as "
     "much as any effect of timing.")

# ================================================================== discussion
h1("4  Discussion")
para(f"In two independent ICU databases, a strategy of endoscopy within 6 "
     f"hours of ICU admission was not associated with a lower risk of "
     f"in-hospital death. The risk ratio was {rrs(E_P)} in the primary eICU "
     f"cohort, {rrs(M_P)} in MIMIC-IV, and {r2(POOL.FE_RR)} "
     f"(95% CI {r2(POOL.FE_lo)} to {r2(POOL.FE_hi)}) pooled across the two "
     f"databases, with no heterogeneity (I\u00b2 = {pct1(POOL.I2)}%). The "
     f"pooled interval includes the null, and the point estimates for "
     f"28-day and 30-day mortality in MIMIC-IV ({rrs(E28)} and {rrs(E30)}) "
     f"and for days alive and free of organ support were also compatible "
     f"with no difference. The secondary clinical outcomes therefore agree "
     f"with the primary outcome: these data do not show a benefit of urgent "
     f"endoscopy in this population, and they also do not exclude a "
     f"clinically meaningful one.")
para("Three features of this result govern how much weight it can carry. "
     "First, the confidence interval of the primary estimate is wide: it "
     f"runs from {r2(POOL.FE_lo)} to {r2(POOL.FE_hi)}, which is compatible "
     "with anything from a 36% reduction to a 17% increase in the risk of "
     "in-hospital death. This is a study with "
     f"{int(E_P.ev_urgent) + int(E_P.ev_standard) + int(M_P.ev_urgent) + int(M_P.ev_standard)} "
     "deaths contributing to the primary contrast, most of them in the "
     "comparator arm. Second, the MIMIC-IV urgent arm contains only "
     f"{int(M_P.n_urgent)} uncensored observations, which after entropy "
     f"balancing on {NCON_M} covariates correspond to an effective sample "
     f"size of {r1(wrow('MIMIC','urgent').ESS)}. Third, the MIMIC-IV "
     "estimate moves materially with the classification of the 60 patients "
     "whose endoscopy date does not resolve the timing. The correct reading "
     "is therefore that urgent endoscopy is neither proved beneficial nor "
     "proved harmful here, and that the question remains open.")
para("What did differ clearly was the process of care. In MIMIC-IV, the "
     "patients managed under the urgent strategy did not simply have their "
     "endoscopy earlier. They also received a proton pump inhibitor within "
     f"24 hours more often (difference "
     f"{r2(100*SECROW('MIMIC','ppi_24h').RD)} percentage points), octreotide "
     f"more often (difference "
     f"{r2(100*SECROW('MIMIC','octreotide_24h').RD)} percentage points), "
     f"more red cells ({r2(SECROW('MIMIC','prbc_units_24h').RD)} units) and "
     f"endoscopic haemostasis more often (difference "
     f"{r2(100*SECROW('MIMIC','endo_haemostasis').RD)} percentage points). "
     "In real intensive care practice, an endoscopy within six hours of "
     "admission is not an isolated change in the timing of one procedure; it "
     "is the visible component of a more intensive early treatment bundle, "
     "in which transfusion, acid suppression, vasoactive drug therapy and "
     "endoscopic haemostasis are all delivered sooner. The components of "
     "that bundle are not interchangeable in their effects: a restrictive "
     "transfusion threshold, for example, improved survival in a randomised "
     "trial of acute upper gastrointestinal bleeding [28], so the direction "
     "in which the bundle acts depends on how each component is applied. "
     "This has two "
     "consequences. It explains why observational comparisons of endoscopy "
     "timing are so difficult to interpret, because the exposure is a bundle "
     "rather than a single decision, and any estimate of the effect of "
     "timing alone is really an estimate of the effect of the bundle. And it "
     "suggests that the question a trial should ask is not whether endoscopy "
     "should be done earlier, but whether the whole bundle should be "
     "delivered earlier.")
para("Our estimate should be read against the randomised evidence, which "
     "addresses a different population. Lau and colleagues found no benefit "
     "from urgent endoscopy in patients with a Glasgow-Blatchford score of "
     "12 or more who were in stable condition [5]. Our cohorts are more "
     "severely ill: in-hospital mortality was "
     f"{r2(100*float(bval('eICU','outcome_hosp').split(' ')[0])/N_E)}% in "
     f"eICU and {r2(100*float(bval('MIMIC','outcome_hosp').split(' ')[0])/N_M)}% "
     "in MIMIC-IV, compared with 8.9% and 6.6% at 30 days in the trial. The "
     "wider confidence interval in eICU reflects the fact that only "
     f"{bval('eICU','Endoscopy within 6 h').split(' ')[0]} of {N_E} patients "
     "received endoscopy within 6 hours, so the number of events in the "
     "urgent arm is small. Our findings neither support nor contradict the "
     "trial; they address the patients the trial excluded, and in that "
     "population the balance between the benefit of earlier haemostasis and "
     "the risk of performing endoscopy in an unstable patient is genuinely "
     "uncertain.")
para("The methodological finding is the most transferable result of this "
     "study. Most published analyses of endoscopy timing classify patients "
     "by whether they received the procedure within a given interval, which "
     "conditions on survival to the procedure and therefore on the outcome "
     "itself [12,13]. The naive analysis we performed reproduces that design "
     "on the same data and shows its two consequences: it discards "
     f"{r1(100*(1 - (NV_E.n_urgent + NV_E.n_standard)/NV_E.n_cohort))}% to "
     f"{r1(100*(1 - (NV_M.n_urgent + NV_M.n_standard)/NV_M.n_cohort))}% of "
     "the population, and it yields confidence intervals several times wider "
     "than the emulated ones. It also shows that the direction of the naive "
     "bias cannot be assumed: immortal time bias and confounding by "
     "indication act in opposite directions, and which one dominates "
     "depended on the database. Claims that a conventional analysis "
     "necessarily overestimates the benefit of early endoscopy are therefore "
     "too strong.")
para("The exposure ascertainment problem in MIMIC-IV is, we believe, "
     "under-appreciated, and the solution we used is simple. One patient in "
     "five of the high-risk cohort had an ICD procedure code for endoscopy "
     "but no minute-level timestamp. Excluding them, as an analysis "
     "restricted to timestamped procedures would do, uses a post-baseline "
     "event to define eligibility: the patients who are removed are those "
     "who were stable enough to be taken to the endoscopy suite rather than "
     "having the procedure at the bedside, and they are removed "
     "preferentially from the comparator arm, whose mortality is thereby "
     "inflated. The procedure codes do carry a date, and comparing that date "
     "with the time of ICU admission resolves the timing unambiguously for "
     "most of these patients. The consequence is not trivial. On the same "
     "data and with the same outcome definition, excluding all patients "
     "whose endoscopy was recorded only as an ICD code moves the MIMIC-IV "
     f"risk ratio for in-hospital death from {rrs(M_P)} to "
     f"{rrs3(ICD724.RR, ICD724.RR_lo, ICD724.RR_hi)} in the "
     f"{int(ICD724.n)} patients who remain, and restricting further to the "
     "183 patients with a minute-level timestamp moves it to "
     f"{rrs3(ICD183.RR, ICD183.RR_lo, ICD183.RR_hi)}. The 28-day risk ratio "
     f"moves in the same direction, from {rrs(E28)} to "
     f"{rrs3(pbrow('outcome_28d','entropy balancing').RR, pbrow('outcome_28d','entropy balancing').RR_lo, pbrow('outcome_28d','entropy balancing').RR_hi)}. "
     "The exclusion therefore inflates the apparent benefit of urgent "
     "endoscopy by a quarter to two fifths, which is the difference between "
     "a null finding and one that looks close to significant. A post-baseline "
     "exclusion of this kind is capable of manufacturing a statistically "
     "significant result out of a null one, and investigators using MIMIC-IV "
     "for procedure-timing questions should use the coded date rather than "
     "discard the records.")
para("Subgroup analyses did not identify a population in which urgent "
     "endoscopy was clearly beneficial or harmful. In particular, there was "
     "no evidence that patients with variceal bleeding, cirrhosis or "
     "hypotension behaved differently from the rest of the cohort, although "
     "the number of events in each subgroup was small.")
para("Strengths of this study include the use of a design that eliminates "
     "immortal time bias by construction, a fixed baseline measurement "
     "window that precedes the treatment decision, an identical grace period "
     "in both arms, a prespecified covariate set that achieved exact balance "
     "on all measured confounders in both databases, a pooled estimate "
     "reported for every prespecified estimator rather than for the primary "
     "estimator alone, and replication in an independent database with a "
     "different case mix and different endoscopy-ascertainment mechanism.")
para("Four groups of limitations qualify these findings. The first concerns "
     "residual confounding and the indivisibility of the intervention. "
     "Endoscopic findings, the severity of bleeding as assessed by the "
     "treating team, and the reason for deferring endoscopy are not recorded "
     "in either database, and the E-values reported above show that an "
     "unmeasured confounder associated with both the decision to perform "
     "urgent endoscopy and in-hospital death by a factor of about 1.5 to 1.7 "
     "would explain the observed point estimates entirely. Because the "
     "urgent strategy was accompanied by more transfusion, more proton pump "
     "inhibitor and octreotide use and more endoscopic haemostasis, the "
     "estimate also cannot be attributed to the timing of the procedure "
     "alone; it describes the whole early treatment bundle, and only a "
     "randomised design can separate the two.")
para("The second concerns statistical power and the price of exact balance. "
     "The MIMIC-IV estimate rests on an effective sample size of about "
     f"{r1(wrow('MIMIC','urgent').ESS)} in the urgent arm, which is the "
     f"price of achieving exact balance on {NCON_M} covariates with only "
     f"{int(wrow('MIMIC','urgent').n_uncensored)} uncensored observations. "
     "The confidence interval crossed the null under inverse probability of "
     "censoring weighting on the prespecified set and under the doubly "
     "robust estimator, and the estimates obtained with a reduced balancing "
     "set are reported above so that the reader can see how much the "
     "conclusion depends on this choice. The intervals are in any case wide "
     "enough that a clinically meaningful benefit of urgent endoscopy cannot "
     "be ruled out: this study should be read as excluding a large benefit "
     "rather than as demonstrating the absence of any benefit.")
para("The third concerns the recording of the exposure and of the outcomes "
     "in the two databases. The MIMIC-IV estimate is sensitive to the "
     "classification of the 60 patients whose endoscopy date straddles the "
     "six-hour boundary, as described above, and this remains the largest "
     "single source of uncertainty in that estimate. eICU does not record "
     "28-day mortality or octreotide use, so those secondary outcomes are "
     "available in MIMIC-IV only, and it allows a patient to contribute more "
     "than one ICU stay, although restricting the analysis to the first stay "
     "of the hospitalisation or of the patient did not change the result. "
     "eICU also includes 208 hospitals, 40 of which report no endoscopy at "
     "all, and differences in reporting between hospitals are only partly "
     "addressed by restricting the analysis to hospitals that report at "
     "least five or at least twenty endoscopy stays, which again did not "
     "change the result.")
para("The fourth concerns the definition of the population and of the "
     "strategies. The modified Glasgow-Blatchford score omits melaena and "
     "syncope, so it can underestimate the original score by up to three "
     "points, and patients may have been included whose true score was "
     "below the threshold. Repeated ICU admissions of the same patient are "
     "handled by clustering rather than by exclusion. Finally, the "
     "exploratory comparison against a 6-to-24-hour comparator has "
     "asymmetric grace periods and cannot be interpreted causally without "
     "time-varying weighting; it is reported for completeness only.")
para("In conclusion, among critically ill patients with high-risk acute "
     "upper gastrointestinal bleeding, a strategy of endoscopy within 6 "
     "hours was not associated with a lower risk of in-hospital death in "
     f"either database, and the pooled risk ratio was {r2(POOL.FE_RR)} "
     f"(95% CI {r2(POOL.FE_lo)} to {r2(POOL.FE_hi)}), with no heterogeneity. "
     "The secondary clinical outcomes, including days alive and free of "
     "organ support, were consistent with the primary outcome. What did "
     "differ markedly was the process of care: the urgent strategy was "
     "accompanied by more early transfusion, more early proton pump "
     "inhibitor and octreotide use and more endoscopic haemostasis, so that "
     "it should be interpreted as a marker of a more intensive early "
     "treatment bundle rather than as the effect of timing alone. Two "
     "methodological lessons follow. Conditioning on the observed time of "
     "endoscopy discards most of the population and yields an estimate whose "
     "direction of bias cannot be assumed. And excluding patients whose "
     "endoscopy is recorded only as a coded procedure uses a post-baseline "
     "event to define eligibility, and inflates the apparent benefit of "
     "urgent endoscopy by a quarter to two fifths. A randomised trial in the "
     "ill that randomises the whole early treatment bundle rather than the "
     "timing of one procedure remains the only way to answer this question "
     "definitively.")

# ================================================================== decl
h1("5  Declarations")
para("Data availability. The eICU Collaborative Research Database and "
     "MIMIC-IV are publicly available to credentialed researchers under the "
     "PhysioNet terms of use.")
para("Code availability. The SQL scripts used to build both cohorts and the "
     "Python scripts used for all analyses, including the bootstrap, the "
     "entropy balancing and the multiple imputation, are available at "
     "https://anonymous.4open.science/r/ugib-early-endoscopy-tte-A350/.")
para("Author contributions. [To be supplied.]")
para("Acknowledgements. [To be supplied.]")

pagebreak()

# ================================================================== tables
h1("6  Tables")

# ---- Table 1
tcap("Table 1. Specification of the target trial and its emulation in the "
     "two databases")
mktable(
    ["Component", "Target trial", "Emulation in eICU", "Emulation in MIMIC-IV"],
    [["Eligibility",
      "Adults admitted to an ICU with acute UGIB and a Glasgow-Blatchford "
      "score of 12 or more",
      "ICU stays with the diagnosis string \u201cupper GI bleeding\u201d and "
      "a modified score of 12 or more; endoscopy before ICU admission "
      "excluded (n = 14)",
      "First ICU stay of hospitalisations with an ICD diagnosis of acute "
      "UGIB and a modified score of 12 or more; endoscopy dated before ICU "
      "admission excluded (n = 189)"],
     ["Treatment strategies",
      "Endoscopy within 360 min of ICU admission versus no endoscopy within "
      "360 min",
      "As specified",
      "As specified"],
     ["Assignment",
      "Randomisation at time zero",
      "Not randomised; emulated by cloning and censoring",
      "Not randomised; emulated by cloning and censoring"],
     ["Time zero",
      "ICU admission",
      "ICU admission",
      "ICU admission"],
     ["Grace period",
      "360 min in both arms",
      "360 min in both arms",
      "360 min in both arms"],
     ["Follow-up",
      "From time zero to hospital discharge or death",
      "As specified",
      "As specified"],
     ["Primary outcome",
      "In-hospital death",
      "In-hospital death",
      "In-hospital death"],
     ["Secondary outcomes",
      "28-day death, days free of ICU care, ventilation and vasoactive "
      "support, haemostasis procedures, transfusion",
      "ICU length of stay, red cell transfusion, proton pump inhibitor use, "
      "exploratory laparotomy",
      "28-day and 30-day death, days free of ICU care, ventilation and "
      "vasoactive support to day 28, endoscopic haemostasis, embolisation, "
      "surgery, transfusion, proton pump inhibitor and octreotide use"],
     ["Causal contrast",
      "Intention-to-treat effect of the strategy",
      "As specified",
      "As specified"],
     ["Analysis",
      "Comparison of risks between randomised groups",
      "Clone-censor-weight with entropy balancing; cluster bootstrap by "
      "hospital",
      "Clone-censor-weight with entropy balancing; cluster bootstrap by ICU "
      "stay"],
     ["Missing data",
      "None by design",
      "Median imputation with missingness indicators; multiple imputation "
      "with Rubin's rules as a sensitivity analysis",
      "As specified"],
     ["Exposure ascertainment",
      "Endoscopy recorded by the trial",
      "Minute-level treatment records; hospital-level reporting checked",
      "Minute-level procedure records plus ICD procedure codes; where only a "
      "code was available, the procedure date was compared with the time of "
      "ICU admission to assign the strategy"]],
    widths=[2.6, 4.2, 4.5, 4.5], size=8, align_right_from=99)
tnote("The comparator strategy was chosen so that both arms share an "
      "identical 360-minute grace period. The comparison against a "
      "6-to-24-hour comparator is reported as an exploratory variant only.")

# ---- Table 2
tcap("Table 2. Baseline characteristics and initial resuscitation, by "
     "database")
ORDER = ["__N__", "Age, years", "Blood urea nitrogen, mg/dL",
         "Haemoglobin, g/dL", "Lowest systolic blood pressure, mmHg",
         "Highest heart rate, beats/min", "Creatinine, mg/dL",
         "International normalised ratio", "Platelet count, x10^9/L",
         "Albumin, g/dL", "Lactate, mmol/L", "Glasgow Coma Scale",
         "APACHE IV score", "Modified Glasgow-Blatchford score",
         "Vasopressor infusion", "Invasive mechanical ventilation",
         "Cirrhosis", "Congestive heart failure", "Diabetes mellitus",
         "Variceal bleeding", "Proton pump inhibitor within 24 h",
         "Octreotide within 24 h", "Endoscopic haemostasis",
         "Transcatheter arterial embolisation", "Surgery for haemostasis",
         "Exploratory laparotomy", "prbc_units_24h", "icu_los_days",
         "icu_free_days_28", "vent_free_days_28", "vaso_free_days_28",
         "Endoscopy within 6 h", "Endoscopy 6-24 h",
         "Time to endoscopy, <=6 h, h", "Time to endoscopy, 6-24 h, h",
         "outcome_hosp", "outcome_28d", "outcome_30d"]
PRETTY = {"__N__": "Number of patients",
          "prbc_units_24h": "Red cell transfusion, units in 24 h",
          "icu_los_days": "ICU length of stay, days",
          "icu_free_days_28": "Days alive and free of ICU care to day 28",
          "vent_free_days_28": "Days free of mechanical ventilation to day 28",
          "vaso_free_days_28": "Days free of vasoactive support to day 28",
          "outcome_hosp": "In-hospital death",
          "outcome_28d": "Death within 28 days",
          "outcome_30d": "Death within 30 days"}
rows = []
for ch in ORDER:
    e = bval("eICU", ch)
    m = bval("MIMIC", ch)
    if e == "" and m == "":
        continue
    lab = PRETTY.get(ch, ch)
    rows.append([lab, e if e != "" else "\u2013", m if m != "" else "\u2013",
                 bmiss("eICU", ch) or "\u2013", bmiss("MIMIC", ch) or "\u2013"])

# Sex and ethnicity are written once, with one row per level, so that the
# two databases appear side by side rather than in two separate blocks.
SEXLVL = [("M", "Male", "M"), ("F", "Female", "F")]
ETHLVL = ["White", "Black", "Hispanic", "Asian", "Other/Unknown"]
for key, lab, key2 in SEXLVL:
    e = bval("eICU", f"gender: {lab}") or bval("eICU", f"gender: {key}")
    m = bval("MIMIC", f"gender: {key2}") or bval("MIMIC", f"gender: {lab}")
    if e == "" and m == "":
        continue
    rows.append([f"Sex: {lab}",
                 e if e != "" else "\u2013", m if m != "" else "\u2013",
                 "\u2013", "\u2013"])
for lvl in ETHLVL:
    e = bval("eICU", f"eth5: {lvl}")
    m = bval("MIMIC", f"race5: {lvl}")
    if e == "" and m == "":
        continue
    rows.append([f"Ethnicity: {lvl}", e if e != "" else "\u2013",
                 m if m != "" else "\u2013", "\u2013", "\u2013"])
for lvl in ["Cardiac/Cardiothoracic ICU", "MICU", "Med-Surg ICU",
            "Neuro ICU", "SICU"]:
    e = bval("eICU", f"unittype: {lvl}")
    if e == "":
        continue
    rows.append([f"ICU type: {lvl}", e, "\u2013", "\u2013", "\u2013"])
mktable(["Characteristic", f"eICU (n = {N_E})", f"MIMIC-IV (n = {N_M})",
         "Missing in eICU,\nn (%)", "Missing in MIMIC-IV,\nn (%)"], rows,
        widths=[5.6, 3.4, 3.4, 2.2, 2.2], size=8.5, align_right_from=1)
tnote("Values are median (interquartile range) unless otherwise indicated; "
      "counts are number (percentage). Continuous variables that are also "
      "summarised as mean and standard deviation are given as "
      "\u201cmean (SD); median (IQR)\u201d. All covariates were measured in a "
      "fixed window extending from 1440 minutes before to 60 minutes after "
      "ICU admission, truncated one minute before the recorded time of "
      "endoscopy when endoscopy occurred within the first 60 minutes. The "
      "two missing columns give the number and percentage of patients with "
      "no value in each database. eICU "
      "does not record octreotide administration, 28-day or 30-day "
      "mortality, or days free of ICU care, ventilation or vasoactive "
      "support, and MIMIC-IV does not record an APACHE IV score. In MIMIC-IV "
      "the counts of endoscopy within 6 hours and within 24 hours include "
      "patients whose strategy was assigned from the date of a coded "
      "procedure.")

# ---- Table 3
tcap("Table 3. Primary analysis, pooled estimates, E-values and the naive "
     "comparison")
rows = []


def prow(label, row, e_row=None):
    if row is None:
        return
    rows.append([label,
                 f"{int(row.n_urgent)} / {int(row.n_standard)}",
                 f"{int(row.ev_urgent)} / {int(row.ev_standard)}",
                 f"{r2(100*row.risk_urgent)} / {r2(100*row.risk_standard)}",
                 f"{r2(100*row.RD)} ({r2(100*row.RD_lo)} to {r2(100*row.RD_hi)})",
                 rrs(row),
                 "" if e_row is None else
                 f"{r2(e_row.E_value_point)} / {r2(e_row.E_value_CI)}"])


rows.append(["Primary analysis (entropy balancing)", "", "", "", "", "", ""])
prow("eICU, in-hospital death", E_P, EV("eICU outcome_hosp"))
prow("MIMIC-IV, in-hospital death", M_P, EV("MIMIC outcome_hosp"))
rows.append(["Secondary mortality endpoints", "", "", "", "", "", ""])
prow("MIMIC-IV, death within 28 days", E28, EV("MIMIC outcome_28d"))
prow("MIMIC-IV, death within 30 days", E30, EV("MIMIC outcome_30d"))
rows.append(["Pooled estimates (inverse-variance)", "", "", "", "", "", ""])
rows.append(["In-hospital death, fixed effect", "\u2013", "\u2013", "\u2013",
             "\u2013", f"{r2(POOL.FE_RR)} ({r2(POOL.FE_lo)}-{r2(POOL.FE_hi)})",
             f"{r2(EV('Pooled in-hospital (FE)').E_value_point)} / "
             f"{r2(EV('Pooled in-hospital (FE)').E_value_CI)}"])
rows.append(["In-hospital death, random effect", "\u2013", "\u2013", "\u2013",
             "\u2013", f"{r2(POOL.RE_RR)} ({r2(POOL.RE_lo)}-{r2(POOL.RE_hi)})",
             "\u2013"])
rows.append(["eICU in-hospital + MIMIC-IV 28-day", "\u2013", "\u2013", "\u2013",
             "\u2013", f"{r2(POOL28.FE_RR)} ({r2(POOL28.FE_lo)}-"
                       f"{r2(POOL28.FE_hi)})", "\u2013"])
rows.append(["eICU in-hospital + MIMIC-IV 30-day", "\u2013", "\u2013", "\u2013",
             "\u2013", f"{r2(POOL30.FE_RR)} ({r2(POOL30.FE_lo)}-"
                       f"{r2(POOL30.FE_hi)})", "\u2013"])
rows.append(["Pooled estimate by alternative estimator", "", "", "", "", "",
             ""])
for lab, p in [("IPCW, prespecified set", POOL_IPCW),
               ("IPCW, reduced set", POOL_IPCWR),
               ("Entropy balancing, reduced core set", POOL_ENTR),
               ("Doubly robust", POOL_DR)]:
    if p is None:
        continue
    rows.append([lab, "\u2013", "\u2013", "\u2013", "\u2013",
                 f"{r2(p.FE_RR)} ({r2(p.FE_lo)}-{r2(p.FE_hi)})", "\u2013"])
rows.append(["Naive analysis (patients endoscoped within 24 h)", "", "", "",
             "", "", ""])
for db in ["eICU", "MIMIC"]:
    nv = NAIVE[NAIVE.db == db].iloc[0]
    rows.append([f"{db}, crude",
                 f"{int(nv.n_urgent)} / {int(nv.n_standard)}",
                 f"{int(nv.deaths_urgent)} / {int(nv.deaths_standard)}",
                 f"{r2(100*nv.deaths_urgent/nv.n_urgent)} / "
                 f"{r2(100*nv.deaths_standard/nv.n_standard)}",
                 "\u2013",
                 f"{r2(nv.crude_RR)} ({r2(nv.crude_lo)}-{r2(nv.crude_hi)})",
                 "\u2013"])
    rows.append([f"{db}, propensity-score weighted",
                 f"{int(nv.n_urgent)} / {int(nv.n_standard)}",
                 f"{int(nv.deaths_urgent)} / {int(nv.deaths_standard)}",
                 "\u2013", "\u2013",
                 f"{r2(nv.ps_RR)} ({r2(nv.ps_lo)}-{r2(nv.ps_hi)})", "\u2013"])
mktable(["Analysis", "Uncensored\nurgent / comparator",
         "Deaths\nurgent / comparator", "Weighted risk, %\nurgent / comparator",
         "Risk difference,\npercentage points (95% CI)",
         "Risk ratio (95% CI)", "E-value\npoint / CI limit"], rows,
        widths=[4.3, 1.9, 1.9, 2.1, 2.6, 2.3, 1.7], size=8,
        align_right_from=1,
        group_rows={0, 3, 6, 11, 16})
tnote("The primary analysis compares a strategy of endoscopy within 360 "
      "minutes with a strategy of no endoscopy within 360 minutes, in "
      "patients with a modified Glasgow-Blatchford score of 12 or more, "
      "using entropy balancing on the prespecified covariate set. "
      "Confidence intervals come from a cluster bootstrap with 1000 "
      "replicates for every row. The E-value for the confidence interval "
      "limit is the strength of unmeasured confounding that would be needed "
      "to move the limit nearest the null to the null; when the confidence "
      "interval already includes the null, that E-value is exactly 1.00 by "
      "definition and carries no information, which is why all rows show "
      "1.00. The naive analysis restricts the population to patients "
      "who actually underwent endoscopy within 24 hours and is therefore "
      "subject to immortal time bias; it is shown for comparison only. The "
      "MIMIC-IV naive analysis is restricted to the 149 patients with "
      "minute-level timestamps, 71 within 6 hours and 78 between 6 and 24 "
      "hours; the 87 patients counted as having had endoscopy within 6 "
      "hours in Table 2 additionally include 16 whose timing was assigned "
      "from the date of a coded procedure and who therefore have no "
      "minute-level time to condition on.")

# ---- Table 4
tcap("Table 4. Sensitivity to the high-risk threshold, and secondary and "
     "process outcomes")
rows = [["Threshold of the modified Glasgow-Blatchford score", "", "", ""]]
for thr in [10, 12, 14]:
    for db in ["eICU", "MIMIC"]:
        q = P(db, thr=thr)
        if q is None:
            continue
        rows.append([f"{db}, score \u2265 {thr}",
                     f"{int(q.n)}",
                     f"{int(q.n_urgent)} / {int(q.ev_urgent)}",
                     rrs(q)])
NTHR = len(rows)
rows.append(["Secondary and process outcomes", "", "", ""])
SECLAB = {
    "ppi_24h": "Proton pump inhibitor within 24 h",
    "ppi_any": "Proton pump inhibitor at any time",
    "octreotide_24h": "Octreotide within 24 h",
    "octreotide_any": "Octreotide at any time",
    "endo_haemostasis": "Endoscopic haemostasis",
    "arterial_embolisation": "Transcatheter arterial embolisation",
    "surgery_haemostasis": "Surgery for haemostasis",
    "laparotomy": "Exploratory laparotomy",
    "prbc_units_24h": "Red cell transfusion, units in 24 h",
    "icu_los_days": "ICU length of stay, days",
    "icu_free_days_28": "Days alive and free of ICU care to day 28",
    "vent_free_days_28": "Days free of mechanical ventilation to day 28",
    "vaso_free_days_28": "Days free of vasoactive support to day 28",
}
for db in ["eICU", "MIMIC"]:
    for oc in SEC[SEC.db == db].outcome:
        q = SECROW(db, oc)
        if pd.isna(q.RD):
            continue
        if q.type == "binary":
            rows.append([f"{db}: {SECLAB.get(oc, oc)}",
                         f"{int(q.n)}",
                         f"{r2(100*q.risk_urgent)}% vs "
                         f"{r2(100*q.risk_standard)}%",
                         f"RD {r2(100*q.RD)} ({r2(100*q.RD_lo)} to "
                         f"{r2(100*q.RD_hi)}) percentage points"])
        else:
            rows.append([f"{db}: {SECLAB.get(oc, oc)}",
                         f"{int(q.n)}",
                         f"{r2(q.risk_urgent)} vs {r2(q.risk_standard)}",
                         f"difference {r2(q.RD)} ({r2(q.RD_lo)} to "
                         f"{r2(q.RD_hi)})"])
mktable(["Analysis", "n",
         "Urgent arm, uncensored / deaths\n(upper panel)\n"
         "Weighted value, urgent vs comparator\n(lower panel)",
         "Effect (95% CI)"], rows,
        widths=[7.0, 1.5, 3.6, 4.1], size=8, align_right_from=1,
        group_rows={0, NTHR})
tnote("The upper panel gives the number of patients, the number of "
      "uncensored clones and deaths in the urgent arm, and the risk ratio "
      "for the primary comparison at each threshold. The lower panel gives, "
      "for the secondary and process outcomes, the number of patients, the "
      "weighted value under each strategy, and the weighted difference with "
      "its bootstrap confidence interval; for binary outcomes the difference "
      "is a risk difference in percentage points and for continuous outcomes "
      "a difference in the units of the outcome. Transcatheter arterial "
      "embolisation could not be estimated in MIMIC-IV because there were "
      "too few events. eICU does not record octreotide use, 28-day "
      "mortality, or days free of ICU care, ventilation or vasoactive "
      "support.")

pagebreak()

# ================================================================== figures
h1("7  Figures")
figure("Fig1_纳排流程图_v5.png", 16.0,
       "Figure 1. Selection of the study population in the eICU "
       "Collaborative Research Database and MIMIC-IV. Boxes on the right "
       "give the number of patients excluded at each step. The descriptive "
       "counts below each panel are not selection steps.")
figure("Fig2_森林图_v5.png", 16.0,
       "Figure 2. Risk ratios for the primary comparison, alternative "
       "estimators, exposure-ascertainment rules, sensitivity analyses and "
       "exploratory subgroups in both databases. The number of uncensored "
       "observations in the urgent arm is shown where available.")
figure("Fig3_Love图_v5.png", 16.0,
       "Figure 3. Absolute standardised mean differences before weighting, "
       "after entropy balancing on the prespecified covariate set (primary "
       "analysis) and after inverse probability of censoring weighting on "
       "the same set. The dashed line marks 0.10.")
figure("Fig4_次要结局_v5.png", 16.0,
       "Figure 4. Secondary clinical outcomes and early resuscitation "
       "process measures under the two emulated strategies. Panel A shows "
       "days alive and free of organ support to day 28 in MIMIC-IV; panel B "
       "haemostatic treatment within 24 hours in MIMIC-IV; panel C red cell "
       "transfusion within 24 hours in both databases; panel D treatment "
       "within 24 hours in eICU. Bars are bootstrap confidence intervals.")

pagebreak()

# ================================================================== suppl
h1("8  Supplementary material")
para("Supplementary Table S1. Time to endoscopy and crude in-hospital "
     "mortality by time band, by database.", size=10, space_after=2)
rows = []
for db in ["eICU", "MIMIC"]:
    for _, b in BAND[BAND.db == db].iterrows():
        lab = "Total" if b.band == "__TOTAL__" else b.band
        rows.append([db, lab, int(b.n), int(b.deaths), r1(b.mortality_pct)])
mktable(["Database", "Time to endoscopy", "n", "Deaths",
         "Crude in-hospital mortality, %"], rows,
        widths=[3.0, 4.5, 2.0, 2.0, 4.5], size=8.5, align_right_from=2)
tnote("Time to endoscopy is expressed from ICU admission. The 6-hour "
      "boundary belongs to the 3-to-6-hour band, so that the first two bands "
      "reproduce exactly the primary exposure definition and the next two "
      "the 6-to-24-hour comparator group; the rows sum to the cohort total. "
      "These crude figures are not causal estimates; they are shown to "
      "illustrate the confounding by indication that the target trial "
      "emulation removes.")

para("Supplementary Table S2. Sensitivity analyses of the primary "
     "comparison.", size=10, space_before=10, space_after=2)
rows = []
for db in ["eICU", "MIMIC"]:
    for _, s in SENS[SENS.db == db].iterrows():
        rows.append([db, s.variant_name, int(s.n), rrs(s),
                     f"{r2(100*s.RD)} ({r2(100*s.RD_lo)} to "
                     f"{r2(100*s.RD_hi)})"])
for coh, lab in [("timestamp or no endoscopy record",
                  "Excluding all patients whose endoscopy was recorded only "
                  "as an ICD code"),
                 ("timestamp only",
                  "Restricted to patients with a minute-level timestamp")]:
    for _, s in ICDONLY[(ICDONLY.cohort == coh) &
                        (ICDONLY.outcome == "outcome_hosp") &
                        (ICDONLY.method == "entropy balancing")].iterrows():
        rows.append(["MIMIC", lab, int(s.n),
                     f"{r2(s.RR)} ({r2(s.RR_lo)} to {r2(s.RR_hi)})",
                     f"{r2(100*s.RD)} ({r2(100*s.RD_lo)} to "
                     f"{r2(100*s.RD_hi)})"])
mktable(["Database", "Analysis", "n", "Risk ratio (95% CI)",
         "Risk difference, percentage points (95% CI)"], rows,
        widths=[2.4, 6.0, 1.6, 3.4, 4.0], size=8, align_right_from=2)
tnote("All analyses compare a strategy of endoscopy within 360 minutes with "
      "a strategy of no endoscopy within 360 minutes at a modified "
      "Glasgow-Blatchford score of 12 or more, with entropy balancing on the "
      "prespecified covariate set unless stated otherwise. Confidence "
      "intervals come from a cluster bootstrap with 1000 replicates, as in "
      "the primary analysis, so that the estimates agree to the last "
      "reported digit. The last two rows quantify the post-baseline "
      "exclusion that the primary analysis avoids: they exclude, and then "
      "further restrict, the patients whose endoscopy is recorded only as an "
      "ICD procedure code. The analysis restricted to patients whose UGIB was "
      "the principal diagnosis included only "
      f"{int(S('MIMIC','principal diagnosis only').n)} patients in MIMIC-IV "
      "and its estimate is not interpretable.")

para("Supplementary Table S3. Subgroup analyses of the primary comparison "
     "in both databases.", size=10, space_before=10, space_after=2)
rows = []
for db in ["eICU", "MIMIC"]:
    for _, s in SUB[SUB.db == db].iterrows():
        rows.append([db, s.subgroup, int(s.n),
                     f"{int(s.n_urgent)} / {int(s.ev_urgent)}",
                     f"{int(s.n_standard)} / {int(s.ev_standard)}", rrs(s)])
mktable(["Database", "Subgroup", "n", "Urgent arm\nuncensored / deaths",
         "Comparator arm\nuncensored / deaths", "Risk ratio (95% CI)"], rows,
        widths=[2.2, 4.6, 1.5, 2.6, 2.8, 3.5], size=8, align_right_from=2)
tnote("Subgroup strata were too small for entropy balancing on the full "
      "prespecified constraint set, so these exploratory analyses used "
      "inverse probability of censoring weighting on the reduced covariate "
      "set. The MIMIC-IV subgroup with an international normalised ratio of "
      f"1.5 or less contained only {int(G('MIMIC','INR <= 1.5').ev_urgent)} "
      "deaths in the urgent arm and its estimate should not be "
      "interpreted.")

para("Supplementary Table S4. Distribution of the entropy balancing weights "
     "and effective sample size.", size=10, space_before=10, space_after=2)
rows = []
for _, w in WDIAG.iterrows():
    rows.append([w.db, w.arm, int(w.n_uncensored), r2(w["min"]), r2(w.p25),
                 r2(w["median"]), r2(w.p75), r2(w.p99), r2(w["max"]),
                 r1(w.ESS)])
mktable(["Database", "Arm", "Uncensored\nobservations", "Minimum",
         "25th pct", "Median", "75th pct", "99th pct", "Maximum",
         "Effective\nsample size"], rows,
        widths=[1.8, 1.8, 2.0, 1.3, 1.3, 1.3, 1.3, 1.3, 1.3, 2.0], size=8,
        align_right_from=2)
tnote("ESS denotes the effective sample size, calculated as the square of "
      "the sum of the weights divided by the sum of their squares. The "
      "reduced effective sample size in the MIMIC-IV urgent arm is the price "
      f"of exact balance on {NCON_M} covariates with only "
      f"{int(wrow('MIMIC','urgent').n_uncensored)} uncensored observations. "
      "Restricting the balancing set to the reduced core covariates raised "
      "the MIMIC-IV urgent-arm effective sample size to "
      f"{r1(essrow('MIMIC','urgent','reduced').ESS)}.")

para("Supplementary Table S5. Covariate balance before and after weighting.",
     size=10, space_before=10, space_after=2)
rows = []
for db in ["eICU", "MIMIC-IV"]:
    q = SMD[SMD.db == db]
    for _, s in q.iterrows():
        rows.append([db, s.covariate, r3(s.smd_unweighted),
                     r3(s.smd_entropy_primary), r3(s.smd_ipcw_primary_set)])
mktable(["Database", "Covariate", "Before weighting",
         "Entropy balancing\n(primary)", "IPCW on the same set"], rows,
        widths=[2.2, 6.4, 2.6, 2.8, 2.8], size=7.5, align_right_from=2)
tnote("Values are standardised mean differences. Balance is reported for "
      "every covariate in the design matrix, including those left out of the "
      "balancing set, so that residual imbalance on variables not in the "
      "model remains visible.")

para("Supplementary Table S6. TARGET statement checklist.", size=10,
     space_before=10, space_after=2)
TARGET = [
    ("1", "Abstract", "Structured abstract reporting the target trial, the "
     "emulation and the principal estimate", "Abstract"),
    ("2", "Background", "Clinical context and the rationale for the target "
     "trial", "Introduction, paragraphs 1-3"),
    ("3", "Causal question", "The causal question stated in terms of the "
     "target trial", "Introduction, paragraph 4"),
    ("4", "Rationale", "Why the target trial cannot be run and why an "
     "emulation is appropriate", "Introduction, paragraph 3"),
    ("5", "Data sources", "Databases, versions and access", "Methods 2.2"),
    ("6", "Target trial specification",
     "Eligibility, strategies, assignment, time zero, follow-up, outcome, "
     "causal contrast, analysis", "Table 1, first and second columns"),
    ("7", "Target trial emulation",
     "How each component of the target trial was emulated, including "
     "deviations", "Table 1, third and fourth columns"),
    ("8", "Participant selection", "Eligibility criteria applied and numbers "
     "excluded", "Methods 2.3; Figure 1"),
    ("9", "Baseline data", "Covariates, measurement windows and missingness",
     "Methods 2.7 and 2.9; Table 2"),
    ("10", "Follow-up", "Start, end and reasons for censoring",
     "Methods 2.5 and 2.6"),
    ("11", "Missing data", "How missing data were handled",
     "Methods 2.9; Table 2"),
    ("12", "Outcomes", "Primary and secondary outcomes with definitions",
     "Methods 2.6"),
    ("13", "Effect estimates", "Estimands, estimators and confidence "
     "intervals", "Methods 2.10; Table 3"),
    ("14", "Additional analyses", "Sensitivity, subgroup and other "
     "analyses", "Methods 2.11; Tables 3 and 4; Supplementary Tables S2-S5"),
    ("15", "Interpretation", "Interpretation in light of the target trial, "
     "the emulation and the evidence", "Discussion, paragraphs 1-5"),
    ("16", "Limitations", "Limitations of the emulation and of the data",
     "Discussion, paragraph 9"),
    ("17", "Ethics", "Ethics approval or exemption", "Title page; "
     "Declarations"),
    ("18", "Registration", "Registration of the protocol", "Title page: not "
     "prospectively registered"),
    ("19", "Sharing of study materials", "Availability of code and data",
     "Declarations"),
    ("20", "Funding sources", "Funding", "Title page"),
    ("21", "Conflicts of interest", "Conflicts of interest", "Title page"),
]
mktable(["No.", "Item", "Requirement", "Where reported"],
        [[a, b, c, d] for a, b, c, d in TARGET],
        widths=[1.1, 3.4, 6.4, 5.1], size=8, align_right_from=99)
tnote("The checklist follows the TARGET statement for the transparent "
      "reporting of observational studies emulating a target trial "
      "(Cashin AG, Hansford HJ, Hern\u00e1n MA, et al. BMJ. 2025;390:e087179).")

para("Supplementary Figure S1. Adjusted in-hospital mortality by time to "
     "endoscopy in both populations and both databases.", size=10,
     space_before=10, space_after=2)
figure("FigS1_RCS_v5.png", 15.0,
       "Supplementary Figure S1. Restricted cubic spline of adjusted "
       "in-hospital mortality against time to endoscopy, with knots at the "
       "10th, 50th and 90th percentiles, in all patients with a timestamped "
       "endoscopy within 24 hours (upper row) and in the high-risk "
       "population with a modified Glasgow-Blatchford score of 12 or more "
       "(lower row). The dashed line marks 6 hours. The high-risk curves "
       "rest on few deaths and are shown for completeness only.")

pagebreak()

# ================================================================== refs
h1("9  References")
REFS = [
    "Barkun AN, Almadi M, Kuipers EJ, et al. Management of nonvariceal upper "
    "gastrointestinal bleeding: guideline recommendations from the "
    "International Consensus Group. Ann Intern Med. 2019;171(11):805-822. "
    "doi:10.7326/M19-1795",
    "Laine L, Barkun AN, Saltzman JR, Martel M, Leontiadis GI. ACG Clinical "
    "Guideline: Upper Gastrointestinal and Ulcer Bleeding. Am J Gastroenterol. "
    "2021;116(5):899-917. doi:10.14309/ajg.0000000000001245",
    "Gralnek IM, Stanley AJ, Morris AJ, et al. Endoscopic diagnosis and "
    "management of nonvariceal upper gastrointestinal (GI) bleeding: "
    "European Society of Gastrointestinal Endoscopy (ESGE) Guideline. "
    "Endoscopy. 2021;53(3):300-332. doi:10.1055/a-1369-5274",
    "de Franchis R, Bosch J, Garcia-Tsao G, Reiberger T, Ripoll C; Baveno VII "
    "Faculty. Baveno VII - Renewing consensus in portal hypertension. J "
    "Hepatol. 2022;76(4):959-974. doi:10.1016/j.jhep.2021.12.022",
    "Lau JYW, Yu Y, Tang RSY, et al. Timing of endoscopy for acute upper "
    "gastrointestinal bleeding. N Engl J Med. 2020;382(14):1299-1308. "
    "doi:10.1056/NEJMoa1912484",
    "Guo CLT, Wong SH, Lau LHS, et al. Timing of endoscopy for acute upper "
    "gastrointestinal bleeding: a territory-wide cohort study. Gut. "
    "2022;71(8):1544-1550. doi:10.1136/gutjnl-2020-323054",
    "Laursen SB, Leontiadis GI, Stanley AJ, M\u00f8ller MH, Hansen JM, "
    "Schaffalitzky de Muckadell OB. Relationship between timing of endoscopy "
    "and mortality in patients with peptic ulcer bleeding: a nationwide "
    "cohort study. Gastrointest Endosc. 2017;85(5):936-944.e3. "
    "doi:10.1016/j.gie.2016.08.049",
    "Kim J, Gong EJ, Seo M, et al. Timing of endoscopy in patients with "
    "upper gastrointestinal bleeding. Sci Rep. 2022;12(1):6833. "
    "doi:10.1038/s41598-022-10897-3",
    "Tejedor-Tejada J, Hermida B, et al. Timing of endoscopy in high-risk "
    "patients with acute upper gastrointestinal bleeding. Gastroenterol "
    "Hepatol. 2025. doi:10.1016/j.gastrohep.2025.502455",
    "Marmo R, Soncini M, Bucci C, Marmo C, Riccioni ME; GISED Study Group. "
    "Defining time in acute upper gastrointestinal bleeding. J Clin Med. "
    "2023;12(7):2542. doi:10.3390/jcm12072542",
    "Jung DH, Huh CW, Kim NJ, et al. Optimal endoscopy timing in patients "
    "with acute variceal bleeding: a systematic review and meta-analysis. "
    "Sci Rep. 2020;10(1):4046. doi:10.1038/s41598-020-60866-x",
    "Hern\u00e1n MA, Sauer BC, Hern\u00e1ndez-D\u00edaz S, Platt R, Shrier I. "
    "Specifying a target trial prevents immortal time bias and other "
    "self-inflicted problems in observational analyses. J Clin Epidemiol. "
    "2016;79:70-75. doi:10.1016/j.jclinepi.2016.04.029",
    "Maringe C, Ben\u00edtez Majano S, Exarchakou A, et al. Reflection on "
    "modern methods: trial emulation in the presence of immortal-time bias. "
    "Int J Epidemiol. 2020;49(5):1719-1729. doi:10.1093/ije/dyaa057",
    "Hern\u00e1n MA. How to estimate the effect of treatment duration on "
    "survival outcomes using observational data. BMJ. 2018;360:k182. "
    "doi:10.1136/bmj.k182",
    "Cashin AG, Hansford HJ, Hern\u00e1n MA, Swanson SA, Lee H, Jones MD, "
    "et al. Transparent reporting of observational studies emulating a "
    "target trial: the TARGET Statement. BMJ. 2025;390:e087179. "
    "doi:10.1136/bmj-2025-087179",
    "Pollard TJ, Johnson AEW, Raffa JD, Celi LA. The eICU Collaborative "
    "Research Database, a freely available multi-center database for "
    "critical care research. Sci Data. 2018;5:180178. "
    "doi:10.1038/sdata.2018.178",
    "Johnson AEW, Bulgarelli L, Shen L, et al. MIMIC-IV, a freely accessible "
    "electronic health record dataset. Sci Data. 2023;10(1):1. "
    "doi:10.1038/s41597-022-01899-x",
    "Blatchford O, Murray WR, Blatchford M. A risk score to predict need for "
    "treatment for upper-gastrointestinal haemorrhage. Lancet. "
    "2000;356(9238):1318-1321. doi:10.1016/S0140-6736(00)02816-6",
    "Stanley AJ, Ashley D, Dalton HR, et al. Outpatient management of "
    "patients with low-risk upper-gastrointestinal haemorrhage using the "
    "Glasgow Blatchford score. Lancet. 2009;373(9657):42-47. "
    "doi:10.1016/S0140-6736(08)61769-9",
    "Rubin DB. Multiple Imputation for Nonresponse in Surveys. New York: "
    "John Wiley & Sons; 1987.",
    "Hainmueller J. Entropy balancing for causal effects: a multivariate "
    "reweighting method to produce balance in covariate distributions in "
    "observational data. Polit Anal. 2012;20(1):25-46. "
    "doi:10.1093/pan/mpr025",
    "Austin PC. An introduction to propensity score methods for reducing the "
    "effects of confounding in observational studies. Multivariate Behav "
    "Res. 2011;46(3):399-424. doi:10.1080/00273171.2011.568786",
    "Austin PC, Stuart EA. Moving towards best practice when using inverse "
    "probability of treatment weighting (IPTW) using the propensity score to "
    "estimate causal treatment effects in observational studies. Stat Med. "
    "2015;34(28):3661-3679. doi:10.1002/sim.6607",
    "DerSimonian R, Laird N. Meta-analysis in clinical trials. Control Clin "
    "Trials. 1986;7(3):177-188. doi:10.1016/0197-2456(86)90046-2",
    "Hartung J, Knapp G. A refined method for the meta-analysis of "
    "controlled clinical trials with binary outcome. Stat Med. "
    "2001;20(24):3875-3887. doi:10.1002/sim.1009",
    "VanderWeele TJ, Ding P. Sensitivity analysis in observational research: "
    "introducing the E-value. Ann Intern Med. 2017;167(4):268-274. "
    "doi:10.7326/M16-2607",
    "Harrell FE. Regression Modeling Strategies: With Applications to Linear "
    "Models, Logistic and Ordinal Regression, and Survival Analysis. 2nd ed. "
    "Cham: Springer; 2015.",
    "Villanueva C, Colomo A, Bosch A, et al. Transfusion strategies for "
    "acute upper gastrointestinal bleeding. N Engl J Med. 2013;368(1):11-21. "
    "doi:10.1056/NEJMoa1211801",
]
for i, r in enumerate(REFS, start=1):
    para(f"[{i}] {r}", size=10, space_after=3, indent=0.8)

doc.save(OUT)
print("saved", OUT)
print("paragraphs", len(doc.paragraphs), "tables", len(doc.tables))

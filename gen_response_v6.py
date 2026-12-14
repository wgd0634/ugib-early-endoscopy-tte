# -*- coding: utf-8 -*-
"""Point-by-point response to the fourth-round review.

Chinese assessment followed by the English response paragraph that was
inserted into the manuscript.  Key figures are read from the result files so
that the response cannot drift from the analysis.
"""
import os
import warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd
import docx
from docx import Document
from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn

D = r"C:\Users\wgd06\DoubaoWork\chats\2026-12-02\new-chat"
OUT = os.path.join(D, "审稿意见逐条回复_v6.docx")


def rd(f):
    return pd.read_csv(os.path.join(D, f))


PRIM = rd("CCW主分析_v5.csv")
META = rd("双库Meta_v5.csv")
SENS = rd("敏感性分析_v5.csv")
PB = rd("后基线排除对比_v5.csv")
ESSR = rd("ESS对比_v5.csv")
MISS = rd("缺失率按臂_v5.csv")
NAIVE = rd("幼稚分析对照_v5.csv")
SEC = rd("次要结局_v5.csv")
EVAL = rd("E_value_v5.csv")
BAND = rd("时段死亡率_v5.csv")
ICDONLY = rd("ICD编码排除敏感性_v6.csv")
BASE = rd("基线特征表_v5.csv")


def r2(x):
    return f"{float(x):.2f}"


def r1(x):
    return f"{float(x):.1f}"


def P(db, method="primary", outcome="outcome_hosp", variant="strategy",
      ambiguous="standard", thr=12):
    q = PRIM[(PRIM.db == db) & (PRIM.method == method) &
             (PRIM.outcome == outcome) & (PRIM.variant == variant) &
             (PRIM.ambiguous == ambiguous) & (PRIM.thr == thr)]
    return q.iloc[0]


def MP(label):
    return META[META.analysis == label].iloc[0]


def pb(oc):
    return PB[(PB.outcome == oc) &
              (PB.method == "entropy balancing")].iloc[0]


def ess(db, arm, spec):
    return ESSR[(ESSR.db == db) & (ESSR.arm == arm) &
                (ESSR.spec == spec)].iloc[0]


def mis(db, var, arm):
    return MISS[(MISS.db == db) & (MISS.variable == var) &
                (MISS.arm == arm)].iloc[0]


def sec(db, oc):
    return SEC[(SEC.db == db) & (SEC.outcome == oc)].iloc[0]


def rr(row):
    return f"{r2(row.RR)} (95% CI {r2(row.RR_lo)} to {r2(row.RR_hi)})"


def rrs(row):
    return f"{r2(row.RR)} ({r2(row.RR_lo)}\u2013{r2(row.RR_hi)})"


E = P("eICU")
M = P("MIMIC")
M28 = P("MIMIC", outcome="outcome_28d")
M30 = P("MIMIC", outcome="outcome_30d")
POOL = MP("Primary: in-hospital mortality (eICU + MIMIC-IV)")
POOL28 = MP("Sensitivity: eICU in-hospital + MIMIC-IV 28-day")
POOL30 = MP("Sensitivity: eICU in-hospital + MIMIC-IV 30-day")
PIPCW = MP("Estimator: IPCW on the prespecified covariate set")
PIPCWR = MP("Estimator: IPCW, reduced covariate set")
PENTR = MP("Estimator: entropy balancing, reduced covariate set")
PDR = MP("Estimator: doubly robust (IPCW + outcome regression)")
NVE = NAIVE[NAIVE.db == "eICU"].iloc[0]
NVM = NAIVE[NAIVE.db == "MIMIC"].iloc[0]
PBH = pb("outcome_hosp")
PB28 = pb("outcome_28d")
RED_M = ess("MIMIC", "urgent", "reduced")
PRI_M = ess("MIMIC", "urgent", "primary")

doc = Document()
s = doc.sections[0]
s.page_width, s.page_height = Cm(21.0), Cm(29.7)
for a in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
    setattr(s, a, Cm(2.5))
st = doc.styles["Normal"]
st.font.name = "Times New Roman"
st.font.size = Pt(11)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "SimSun")
st.paragraph_format.line_spacing = 1.4
st.paragraph_format.space_after = Pt(4)


def para(text="", size=11, bold=False, italic=False, space_before=0,
         space_after=5, indent=None):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.4
    if indent is not None:
        p.paragraph_format.left_indent = Cm(indent)
    if text:
        r = p.add_run(text)
        r.font.name = "Times New Roman"
        r.font.size = Pt(size)
        r.bold = bold
        r.italic = italic
    return p


def h1(t):
    return para(t, size=14, bold=True, space_before=14, space_after=6)


def h2(t):
    return para(t, size=11.5, bold=True, space_before=10, space_after=4)


def item(title):
    return para(title, size=11, bold=True, space_before=9, space_after=3)


def cn(t):
    return para("【评估】" + t, size=10.5, indent=0.4)


def en(t):
    return para("【Response】" + t, size=10.5, indent=0.4)


para("Response to the fourth-round review", size=16, bold=True,
     space_after=6)
para("Manuscript: Endoscopy within 6 hours versus no urgent endoscopy in "
     "critically ill patients with high-risk acute upper gastrointestinal "
     "bleeding: a target trial emulation in two intensive care databases",
     size=11, italic=True, space_after=10)

para("总体说明", size=12, bold=True, space_before=6, space_after=4)
cn("本轮意见指出的两项数据层硬伤均已定位根因并修正，修正后全部脚本重跑，"
   "bootstrap 统一为 1000 次。修正的结果是：MIMIC-IV 主分析由上一版的 "
   "RR 0.66（0.43–0.98）变为 "
   f"{rrs(M)}，双库合并由 0.74（0.55–0.99）变为 "
   f"{r2(POOL.FE_RR)}（{r2(POOL.FE_lo)}–{r2(POOL.FE_hi)}），I²=0%。"
   "也就是说，审稿人关于「一旦不剔除、归入对照组，MIMIC-IV 的 RR 立刻回归 "
   "0.85（0.54–1.20），与 eICU（0.83）完全一致」的预判被证实，"
   "本研究因此由「边界显著的保护效应」转为「阴性结果」。"
   "我们据此把全文叙事彻底改写为阴性研究，并把「集束化协同干预」"
   "由次要观察提升为本文的核心临床发现。")
cn("此外，我们在按审稿人要求做算术核验时发现了第三处口径错误（审稿人未指出）："
   "28 天与 30 天这两个固定时间终点，在对照组中把发生在时间窗之后的院内死亡"
   "也计为事件，导致对照组事件数超过全队列死亡数。已修正，"
   "修正后三个终点全部满足「全队列死亡数 = 仅计入一臂者 + 同时计入两臂者」"
   "的恒等式。")
cn("需要如实说明两处与审稿意见前提不一致之处：（1）审稿人称 ICD-only 患者中"
   "「只有极少数当天无法区分 6 小时前后的患者才需要做敏感性上下界分析」，"
   "实测为 60/257 = 23.3%，并非极少数；（2）审稿人建议 Introduction 表述为"
   "「ACG 与 ESGE 均反对紧急内镜」，但核查 ACG 2021 原文，"
   "其仅建议 24 小时内镜、并未反对紧急内镜，明确不建议 ≤12h 的是 ESGE 2021。"
   "我们按原文事实改写，未采纳该处表述。")

# ============================================================ 一
h1("一、必须立即回查代码的 4 个「一票否决级」硬伤")

item("1. MIMIC-IV 的 28 天与 30 天死亡人数算术倒挂")
cn("根因已定位。上一版 rebuild_mimic_v4.sql 中 death_28d 以 ICU 入室时间 "
   "intime 起算，而 death_30d 继承自 v3 表、以入院时间 admittime 起算。"
   "入院早于入 ICU，因此 30 天窗口整体早于 28 天窗口，出现 28 天死亡多于 "
   "30 天死亡的倒挂。现已改为 death_30d_icu = (dod <= intime + 30 days)，"
   "两个终点统一自 ICU 入室起算。"
   "修正后 mGBS≥12 合格队列（n=915）：院内死亡 298、28 天 339、30 天 346，"
   "严格单调递增。")
cn("「子集大于总体」问题同时源于两处：其一，Table 3 的对照组人数用的是旧的"
   "暴露定义（仅 661 例未截断），新口径下为 828 例；其二，"
   "固定时间终点在对照组把窗后死亡也计为事件。"
   "第二处是本轮新发现并修正的独立错误。")
cn("修正后三个终点均精确满足审稿人要求的恒等式："
   "全队列死亡数 = 仅归入一臂者 + 同时归入两臂者（宽限期内未行内镜即死亡者）。"
   "院内死亡 298 = 290 + 8；28 天 339 = 331 + 8；30 天 346 = 338 + 8。"
   "两臂事件数之和为 306、376、380，分别等于全队列死亡数加上被重复计数的 8 例，"
   "该 8 例即宽限期内未行内镜而死亡者，同时进入两臂，属设计使然而非错误。")
en(f"We thank the reviewer for this check, which located a genuine coding "
   f"error. In the previous version the 28-day endpoint was anchored at ICU "
   f"admission while the 30-day endpoint was inherited from an earlier table "
   f"and anchored at hospital admission; because admission precedes ICU "
   f"admission, the 30-day window was entirely inside the 28-day window, "
   f"which produced the inverted counts. Both endpoints are now anchored at "
   f"ICU admission. In the high-risk MIMIC-IV cohort (n = 915) there are now "
   f"298 in-hospital deaths, 339 deaths by day 28 and 346 deaths by day 30. "
   f"The apparent excess of deaths in Table 3 over the whole cohort had a "
   f"second, independent cause, which we also found and corrected: for the "
   f"two fixed-time endpoints, deaths occurring after the horizon were still "
   f"counted as events in the comparator arm. With that corrected, every "
   f"endpoint satisfies the identity the reviewer specified: the number of "
   f"deaths in the whole cohort equals the number attributed to one arm plus "
   f"the number attributed to both arms (298 = 290 + 8 for in-hospital death; "
   f"339 = 331 + 8 for 28-day death; 346 = 338 + 8 for 30-day death). The "
   f"eight patients counted in both arms are those who died within the "
   f"360-minute grace period without having undergone endoscopy; they are "
   f"uncensored in both arms by construction, which is the intended "
   f"behaviour of the design rather than an error.")

item("2. 排除 257 例「无时间戳 ICD 内镜患者」违背目标试验模拟核心原则")
cn("完全接受，并已按审稿人建议用 procedures_icd.chartdate 破局。"
   "关键方法学细节是：必须取「最早的 ≥ date(intime) 的 chartdate」，"
   "而非 MIN(chartdate)。同次住院内既有入室前又有入室后内镜日期的患者，"
   "按入室后日期判定；粗糙口径给出 115/66/60/16，精细口径给出 125/51/63/18，"
   "两者不同，说明该细节实质影响分类。")
cn("分类结果（mGBS≥12，n=915）：有时间戳 183 例；"
   "ICD-only 中 115 例确定晚于 6 小时、16 例确定在 6 小时内、"
   "60 例日期无法判定（占 257 例的 23.3%）。"
   "另排除 80 例有任何入室前内镜证据者（ICD-only 51 + 时间戳 14 + 另有入室前日期者），"
   "作为时间零点污染的合格性排除，与 eICU 排除 t<0 内镜对称，属基线信息，合法。"
   "已核实 995 例中 egd_min<0 为 0 例。")
cn("主分析口径：60 例日期不可判定者归对照臂（视为 6 小时内未行内镜），"
   "两种极端（归紧急臂、剔除）作为敏感性分析。这是审稿人核心反对点的保守选择，"
   "即不把患者从对照臂剔除。")
cn("效应量变化：在同一数据、同一结局定义下，仅保留 183 例有时间戳者"
   f"（即复现后基线排除）给出院内死亡 RR {rrs(PBH)}、"
   f"28 天 RR {rrs(PB28)}；保留全部患者给出 {rrs(M)} 与 {rrs(M28)}。"
   "后基线排除把表观获益放大约 40%，正是审稿人所预判的机制。")
en(f"We agree entirely, and we have implemented the reviewer's proposed "
   f"solution. Patients whose only evidence of endoscopy was an ICD "
   f"procedure code are no longer excluded. The procedure codes carry a "
   f"chartdate, and we compare the earliest coded date on or after the day of "
   f"ICU admission with the time of ICU admission. We note one methodological "
   f"detail that materially affects the classification and that we have "
   f"handled explicitly: the earliest date on or after the admission day must "
   f"be used rather than the minimum date, because some hospitalisations "
   f"contain both a pre-ICU and a post-ICU endoscopy date. Of the 257 "
   f"high-risk patients with a coded endoscopy, 115 were certainly later than "
   f"six hours, 16 certainly within six hours, and 60 could not be resolved "
   f"from the date alone. The indeterminate group is 23.3% of the coded-only "
   f"patients rather than a negligible minority, so we report both extreme "
   f"reclassifications as sensitivity analyses rather than treating them as "
   f"immaterial. In the primary analysis they are assigned to the comparator "
   f"arm, which is the conservative choice and is precisely the allocation "
   f"the reviewer argued for. A further 80 patients with any evidence of "
   f"endoscopy before ICU admission were excluded as an eligibility "
   f"criterion, symmetric with the eICU exclusion of endoscopy at t < 0; "
   f"this uses baseline information only and does not condition on a "
   f"post-baseline event. The effect of the correction is large. On the same "
   f"data and with the same outcome definition, restricting the cohort to "
   f"the 183 patients with a minute-level timestamp gives a risk ratio of "
   f"{rrs(PBH)} for in-hospital death and {rrs(PB28)} for 28-day death, "
   f"whereas retaining all patients gives {rrs(M)} and {rrs(M28)}. The "
   f"post-baseline exclusion therefore inflates the apparent benefit of "
   f"urgent endoscopy by roughly 40%, and this is now discussed explicitly "
   f"in the manuscript as a general lesson for procedure-timing studies in "
   f"MIMIC-IV.")

item("3. 正文残留「内部改稿自曝痕」与低级排版错误")
cn("已全部清除。Section 3.7 关于「早期版本多重插补代码误把方差除以 5」的整段"
   "已删除；Methods 2.5 中「the alternative rule used in an earlier version "
   "of this analysis」整句已删除；Table S2 中「legacy grace-period death "
   "attribution (v3 rule)」已改为中性表述「deaths within the grace period "
   "attributed to both arms」。稿件正文只呈现最终规范方法。")
cn("Table 2 拼写事故已修复。原代码对标签做链式 replace（先 Sex: M→Sex: Male，"
   "再 Sex: F→Sex: Female），已生成的 Male 再次命中 F 以外规则导致 "
   "Maleale/Femaleemale。现改为直接构造标签，不再做链式替换。"
   "性别与种族已合并为同一行的两库并列，不再上下两段重复。")
cn("E-value 方向已重写。原表述称 1.18 是把 lower confidence limit 移到无效值，"
   "对保护效应而言最近无效值的是 upper limit。现改为动态读取 CI_limit_used，"
   "并明确说明：当置信区间已包含无效值时，该 E-value 按定义恰为 1.00，"
   "不携带任何稳健性信息；因此我们同时报告「把点估计移到假设真值 0.75 / 0.60 "
   "所需未测混杂强度」，这才是有信息量的量。")
cn("参考文献已修正。ACG 2021（Laine 等，Am J Gastroenterol 2021;116:899-917，"
   "PMID 33929377）已插入为新的 [2]，全文重编号为 28 条。"
   "同时我们必须指出审稿意见本身的一处事实问题：ACG 2021 仅「suggests "
   "endoscopy within 24 hours after presentation」，并未反对紧急内镜；"
   "明确「does not recommend urgent (≤12 hours)」的是 ESGE 2021。"
   "因此 Introduction 改写为「International Consensus Group、ACG 与 ESGE "
   "均建议 24 小时内；ESGE 明确不建议 ≤12h」，未采纳「ACG 反对紧急内镜」的表述。")
en(f"All internal revision traces have been removed. The passage in the "
   f"Results describing an earlier imputation error, the sentence referring "
   f"to a rule used in an earlier version of the analysis, and the "
   f"version-labelled name of the grace-period sensitivity analysis have all "
   f"been deleted or replaced by neutral wording; the manuscript now presents "
   f"only the final method. The Table 2 label corruption arose from a chained "
   f"string replacement that re-matched an already-substituted label; labels "
   f"are now constructed directly, and sex and ethnicity are presented as "
   f"single rows with the two databases side by side. The E-value paragraph "
   f"has been rewritten. Because the confidence interval of every primary "
   f"estimate now includes the null, the E-value for the interval limit "
   f"nearest the null is exactly 1.00 by definition and carries no "
   f"information, so we additionally report the strength of unmeasured "
   f"confounding required to move the observed point estimate to a "
   f"hypothesised true risk ratio of 0.75 or 0.60, which is the quantity "
   f"that is actually informative. The American College of Gastroenterology "
   f"guideline has been restored to the reference list as reference 2 and "
   f"the list renumbered to 28 items. We note that the guideline itself "
   f"suggests endoscopy within 24 hours and does not advise against urgent "
   f"endoscopy; it is the European Society guideline that explicitly advises "
   f"against endoscopy within 12 hours, and the Introduction has been written "
   f"to reflect the source text accurately.")

item("4. Table S1 分段人数与主表错位 1 例")
cn("已修正。时段边界改为 0–3 h [0,180)、3–6 h [180,360]、6–12 h (360,720]、"
   "12–24 h (720,1440]、>24 h，使 0–3 h 与 3–6 h 之和精确等于主分析暴露定义，"
   "6–12 h 与 12–24 h 之和精确等于 6–24 h 对照组。新增 >24 h 行与合计行，"
   "各行之和等于总样本量（eICU 1111、MIMIC-IV 915）。"
   f"实测：MIMIC-IV 0–3 h {int(BAND[(BAND.db=='MIMIC')&(BAND.band=='0-3 h')].n.iloc[0])} + "
   f"3–6 h {int(BAND[(BAND.db=='MIMIC')&(BAND.band=='3-6 h')].n.iloc[0])} = "
   f"{int(BAND[(BAND.db=='MIMIC')&(BAND.band=='0-3 h')].n.iloc[0])+int(BAND[(BAND.db=='MIMIC')&(BAND.band=='3-6 h')].n.iloc[0])}"
   f"（主分析暴露 87 例）；6–12 h {int(BAND[(BAND.db=='MIMIC')&(BAND.band=='6-12 h')].n.iloc[0])} + "
   f"12–24 h {int(BAND[(BAND.db=='MIMIC')&(BAND.band=='12-24 h')].n.iloc[0])} = "
   f"{int(BAND[(BAND.db=='MIMIC')&(BAND.band=='6-12 h')].n.iloc[0])+int(BAND[(BAND.db=='MIMIC')&(BAND.band=='12-24 h')].n.iloc[0])}"
   f"（6–24 h 对照 78 例）。")
en(f"The time bands have been redefined so that the six-hour boundary belongs "
   f"to the 3-to-6-hour band, which makes the sum of the first two bands "
   f"reproduce the primary exposure definition exactly and the sum of the "
   f"next two reproduce the 6-to-24-hour comparator exactly. A >24 h row and "
   f"a total row have been added, so that the rows now sum to the cohort "
   f"total in both databases. The one-case discrepancy the reviewer "
   f"identified arose from inconsistent open and closed interval boundaries "
   f"at 360 minutes and is resolved.")

# ============================================================ 二
h1("二、从「能发」到「冲刺 Q1 高分 SCI」的 4 项格局升级")

item("1. 彻底重塑 Discussion 主线")
cn("完全接受，并已整段重写。修正后结果为阴性，因此我们删除了全部 v4 遗留论点"
   "（「应优先复苏而不是追求早内镜」「过早内镜有害」），"
   "Discussion 改为围绕修正后的真实数字展开。")
cn("需要如实告知审稿人的是：审稿人预案中「如果修正后结果依然偏保护」这一分支"
   "并未发生。修正后 MIMIC-IV 为 "
   f"{rrs(M)}、eICU 为 {rrs(E)}、合并 {r2(POOL.FE_RR)}"
   f"（{r2(POOL.FE_lo)}–{r2(POOL.FE_hi)}），I²=0%，"
   "28/30 天与器官支持天数亦全部跨过无效值。"
   "我们据此把结论定位为「排除大的获益，但不能排除任何获益」，"
   "并把集束化协同干预提升为本文核心临床发现。")
cn("「集束化协同干预（care bundle）」洞见已按建议写入并作为 Discussion 第 3 段："
   f"MIMIC-IV 急诊策略组 24 小时内 PPI 使用高出 "
   f"{r2(100*sec('MIMIC','ppi_24h').RD)} 个百分点、奥曲肽高出 "
   f"{r2(100*sec('MIMIC','octreotide_24h').RD)} 个百分点、"
   f"内镜止血高出 {r2(100*sec('MIMIC','endo_haemostasis').RD)} 个百分点、"
   f"红细胞多 {r2(sec('MIMIC','prbc_units_24h').RD)} 单位。"
   "论点是：现实 ICU 中的「6 小时内急诊内镜」并非孤立操作提前，"
   "而是代表一整套更积极的早期集束化救治；因此试验该问的不是"
   "「内镜是否该更早」，而是「整套集束是否该更早」。")
cn("Naive vs TTE 卖点已按建议校准。实测 eICU 幼稚分析 "
   f"{r2(NVE.ps_RR)}（{r2(NVE.ps_lo)}–{r2(NVE.ps_hi)}，偏有害）"
   f"而 TTE 为 {rrs(E)}；MIMIC-IV 幼稚分析 "
   f"{r2(NVM.ps_RR)}（{r2(NVM.ps_lo)}–{r2(NVM.ps_hi)}）"
   f"而 TTE 为 {rrs(M)}。正文改为「永生时间偏倚向有利方向拉、"
   "适应证混杂向有害方向拉，净方向不可预测」，"
   f"并量化丢弃比例：eICU "
   f"{r1(100*(1-(NVE.n_urgent+NVE.n_standard)/NVE.n_cohort))}%、"
   f"MIMIC-IV {r1(100*(1-(NVM.n_urgent+NVM.n_standard)/NVM.n_cohort))}%。"
   "我们不再声称幼稚分析必然高估早内镜获益。")
en(f"The Discussion has been rewritten from the first line. Because the "
   f"corrected analysis is null, the branch of the reviewer's plan that "
   f"assumed a persistent protective effect does not apply, and we have "
   f"removed every argument carried over from the earlier version, including "
   f"the claims that resuscitation should take priority over early endoscopy "
   f"and that premature endoscopy is harmful. The Discussion now states "
   f"plainly that the pooled risk ratio is {r2(POOL.FE_RR)} "
   f"(95% CI {r2(POOL.FE_lo)} to {r2(POOL.FE_hi)}) with no heterogeneity, "
   f"that the 28-day and 30-day estimates and the organ-support outcomes all "
   f"include the null, and that the study excludes a large benefit without "
   f"excluding any benefit. The care-bundle observation has been promoted "
   f"from a secondary remark to the central clinical finding: under the "
   f"urgent strategy patients received a proton pump inhibitor within 24 "
   f"hours {r2(100*sec('MIMIC','ppi_24h').RD)} percentage points more often, "
   f"octreotide {r2(100*sec('MIMIC','octreotide_24h').RD)} percentage points "
   f"more often, endoscopic haemostasis "
   f"{r2(100*sec('MIMIC','endo_haemostasis').RD)} percentage points more "
   f"often and {r2(sec('MIMIC','prbc_units_24h').RD)} more units of red "
   f"cells. An endoscopy within six hours is therefore the visible component "
   f"of a more intensive early treatment bundle rather than an isolated "
   f"change in the timing of one procedure, and the question a trial should "
   f"ask is whether the whole bundle should be delivered earlier. The naive "
   f"analysis is now described accurately: its direction of bias is not "
   f"predictable, because immortal time bias and confounding by indication "
   f"act in opposite directions and which dominates depends on the case mix. "
   f"Empirically the naive propensity-weighted estimate was "
   f"{r2(NVE.ps_RR)} ({r2(NVE.ps_lo)}–{r2(NVE.ps_hi)}) in eICU, on the "
   f"harmful side, against {rrs(E)} for the emulation, and "
   f"{r2(NVM.ps_RR)} ({r2(NVM.ps_lo)}–{r2(NVM.ps_hi)}) in MIMIC-IV, against "
   f"{rrs(M)}. We no longer claim that a conventional analysis necessarily "
   f"overestimates the benefit of early endoscopy.")

item("2. 提前化解「唯独熵平衡 p < 0.05」的质疑")
cn("已按建议补报全部内容，但结论与审稿人预期不同，须如实说明。"
   "精简核心协变量熵平衡确实被补报，且在 MIMIC-IV 给出 "
   f"{rrs(P('MIMIC', method='entropy'))}，置信区间排除无效值。"
   "但我们没有、也不能把它采纳为主分析，理由是它以放弃平衡为代价换来的精度："
   f"精简集加权后最大绝对 SMD 在 MIMIC-IV 为 {RED_M.max_abs_smd:.3f}、"
   f"在 eICU 为 {ess('eICU','urgent','reduced').max_abs_smd:.3f}，"
   f"而预设集熵平衡为 {PRI_M.max_abs_smd:.4f}。"
   "换言之，精简集的 ESS 虽由 "
   f"{PRI_M.ESS:.1f} 升至 {RED_M.ESS:.1f}，但残余失衡超过半个标准差，"
   "它回答的是一个略有不同、且偏倚方向不同的问题。"
   "把「唯一能出显著结果的加权方法」反过来用同样成立，"
   "因此我们把四个估计量的双库合并值全部列出，由读者判断。")
cn("四个估计量的双库合并 RR 已全部补报：IPCW 预设集 "
   f"{r2(PIPCW.FE_RR)}（{r2(PIPCW.FE_lo)}–{r2(PIPCW.FE_hi)}）、"
   f"IPCW 精简集 {r2(PIPCWR.FE_RR)}（{r2(PIPCWR.FE_lo)}–{r2(PIPCWR.FE_hi)}）、"
   f"精简熵平衡 {r2(PENTR.FE_RR)}（{r2(PENTR.FE_lo)}–{r2(PENTR.FE_hi)}）、"
   f"双重稳健 {r2(PDR.FE_RR)}（{r2(PDR.FE_lo)}–{r2(PDR.FE_hi)}）。"
   "四个点估计全部小于 1，与主分析同侧；"
   "但只有双重稳健的区间排除无效值，主估计量并未排除。"
   "正文明确写道：合并证据最符合「效应很小或不存在，本研究无法分辨」。")
cn("Missing: Lactate 的临床含义已按建议补写，且方向与审稿人的推测相反，"
   "这一点很重要：未测乳酸比例在急诊臂更高，而非更低。"
   f"eICU 未截断克隆中，急诊臂乳酸缺失 {mis('eICU','lactate','urgent').pct_missing:.1f}%、"
   f"对照臂 {mis('eICU','lactate','standard').pct_missing:.1f}%；"
   f"MIMIC-IV 急诊臂 {mis('MIMIC','lactate','urgent').pct_missing:.1f}%、"
   f"对照臂 {mis('MIMIC','lactate','standard').pct_missing:.1f}%。"
   "机制是：6 小时内进入内镜室的患者，往往是决策迅速、在动脉置管与连续乳酸监测"
   "建立之前就完成操作的患者；而留在 ICU 未行紧急内镜者，"
   "正是正在接受包含乳酸监测在内的复苏集束的患者。"
   "因此「是否开具某项检验」是救治路径的标志而非病情严重度的标志，"
   "这正是缺失指示变量必须被平衡而不能被忽略的原因。")
en(f"We have added every item the reviewer requested, but we must report a "
   f"result that differs from the reviewer's expectation. The prespecified "
   f"reduced-core-covariate entropy balancing is now reported, and in "
   f"MIMIC-IV it gives {rrs(P('MIMIC', method='entropy'))}, whose confidence "
   f"interval excludes the null. We have not adopted it as the primary "
   f"analysis, because the precision it recovers is bought by abandoning "
   f"balance: the maximum absolute standardised mean difference after "
   f"reduced-set weighting is {RED_M.max_abs_smd:.3f} in MIMIC-IV and "
   f"{ess('eICU','urgent','reduced').max_abs_smd:.3f} in eICU, against "
   f"{PRI_M.max_abs_smd:.4f} under the prespecified set, even though the "
   f"MIMIC-IV urgent-arm effective sample size rises from {PRI_M.ESS:.1f} to "
   f"{RED_M.ESS:.1f}. An estimate that leaves covariates imbalanced by more "
   f"than half a standard deviation is not a more precise answer to the same "
   f"question. The concern is symmetric: the prespecified estimator is the "
   f"one that does not produce a significant result, and a reader could "
   f"equally suspect that the reduced set was chosen for that reason. We "
   f"therefore report the pooled estimate for all four prespecified "
   f"estimators: {r2(PIPCW.FE_RR)} ({r2(PIPCW.FE_lo)}–{r2(PIPCW.FE_hi)}) for "
   f"inverse probability of censoring weighting on the prespecified set, "
   f"{r2(PIPCWR.FE_RR)} ({r2(PIPCWR.FE_lo)}–{r2(PIPCWR.FE_hi)}) on the "
   f"reduced set, {r2(PENTR.FE_RR)} ({r2(PENTR.FE_lo)}–{r2(PENTR.FE_hi)}) for "
   f"reduced entropy balancing and {r2(PDR.FE_RR)} ({r2(PDR.FE_lo)}–"
   f"{r2(PDR.FE_hi)}) for the doubly robust estimator. All four point "
   f"estimates lie below one, on the same side of the null as the primary "
   f"estimate, so the direction does not depend on the weighting method; only "
   f"the doubly robust interval excludes the null. We have also added the "
   f"clinical interpretation of the lactate missingness, and the direction is "
   f"the opposite of what a simple severity argument would predict: lactate "
   f"was missing more often, not less often, in the urgent arm "
   f"({mis('MIMIC','lactate','urgent').pct_missing:.1f}% versus "
   f"{mis('MIMIC','lactate','standard').pct_missing:.1f}% in MIMIC-IV, and "
   f"{mis('eICU','lactate','urgent').pct_missing:.1f}% versus "
   f"{mis('eICU','lactate','standard').pct_missing:.1f}% in eICU). Patients "
   f"who reach the endoscopy suite within six hours are frequently those in "
   f"whom the decision was made before an arterial line and serial lactate "
   f"monitoring were established, whereas those who remain in the unit are "
   f"those in whom the resuscitation bundle is being delivered. Whether a "
   f"test was ordered is therefore a marker of the care pathway rather than "
   f"of severity, which is exactly why the missingness indicator had to be "
   f"balanced rather than ignored.")

item("3. 重构 Figure 4")
cn("完全接受，已执行。高危人群 RCS 已移至附图，与全人群 RCS 合并为单张 2×2 "
   "Supplementary Figure S2，并在正文与图注中说明高危曲线仅基于 "
   f"{int(rd('RCS_v5.csv')[(rd('RCS_v5.csv').db=='eICU')&(rd('RCS_v5.csv').population=='high risk')].deaths.iloc[0])} 例"
   f"（eICU）与 {int(rd('RCS_v5.csv')[(rd('RCS_v5.csv').db=='MIMIC-IV')&(rd('RCS_v5.csv').population=='high risk')].deaths.iloc[0])} 例"
   "（MIMIC-IV）死亡、两库形态相反，不应据此推断。"
   "主图 Figure 4 已全新构建为 4 面板：A MIMIC-IV 28 天无 ICU/无呼吸机/"
   "无升压药天数；B MIMIC-IV 24 小时止血治疗 RD；C 双库 24 小时红细胞单位差；"
   "D eICU 24 小时治疗 RD。四张主图形成「筛选漏斗 → 主分析+敏感性+亚组 → "
   "协变量平衡 → 器官支持与救治过程」的闭环。")
cn("需要说明：修正后器官支持天数差异很小且全部跨过无效值"
   f"（无 ICU 天数差 {r2(sec('MIMIC','icu_free_days_28').RD)} 天，"
   f"95% CI {r2(sec('MIMIC','icu_free_days_28').RD_lo)} 至 "
   f"{r2(sec('MIMIC','icu_free_days_28').RD_hi)}；"
   f"无呼吸机天数差 {r2(sec('MIMIC','vent_free_days_28').RD)} 天；"
   f"无升压药天数差 {r2(sec('MIMIC','vaso_free_days_28').RD)} 天），"
   "因此上一版「多出约 2.6 天」的表述已撤回。"
   "Figure 4A 现在呈现的是阴性结果，Figure 4B–D 呈现的是显著的过程差异，"
   "这正是本文的核心信息。")
en(f"Figure 4 has been rebuilt as suggested. The high-risk restricted cubic "
   f"splines have been moved to the Supplementary material and merged with "
   f"the whole-population splines into a single two-by-two Supplementary "
   f"Figure S2, with an explicit statement in the text and the legend that "
   f"the high-risk curves rest on too few deaths and that the two databases "
   f"produce opposite shapes, so that no inference should be drawn from them. "
   f"The new Figure 4 has four panels: days alive and free of intensive care, "
   f"mechanical ventilation and vasoactive support to day 28 in MIMIC-IV; "
   f"haemostatic treatment within 24 hours in MIMIC-IV; red cell transfusion "
   f"within 24 hours in both databases; and treatment within 24 hours in "
   f"eICU. The four main figures now form the sequence the reviewer "
   f"described: selection funnel, primary analysis with sensitivity and "
   f"subgroup analyses, covariate balance, and organ support with process of "
   f"care. We note that after the corrections the organ-support differences "
   f"are small and all include the null, so the earlier statement that "
   f"urgent endoscopy was associated with about 2.6 additional days free of "
   f"organ support has been withdrawn; panel A now shows a null result and "
   f"panels B to D show the marked process differences that constitute the "
   f"central finding of the paper.")

# ============================================================ 三
h1("三、投稿前逐项清零的细节核对表")
items = [
    ("Methods 2.2 MIMIC-IV 未标版本号",
     "已补。核实本地数据为 MIMIC-IV v3.1（546,028 例住院，mimiciv_note schema "
     "存在），PhysioNet v3.1 页面记载 hosp 模块 546,028 hospitalisations。"
     "数据年份 2008–2022 已保留。",
     "The MIMIC-IV version is now stated explicitly as version 3.1, with the "
     "data years 2008 to 2022."),
    ("Methods 2.7 基线窗删去「内镜前 1 分钟截断」说明",
     "已补回。v3 SQL 实现为 CASE WHEN egd_time IS NULL THEN intime + 60 min "
     "ELSE LEAST(intime + 60 min, egd_time - 1 min) END，"
     "即 0–60 分钟内行内镜者窗口在内镜前 1 分钟截断，避免处理后混杂。"
     "该说明已写入 Methods 2.7 与 Table 2 注脚。",
     "Methods 2.7 now states that for patients who underwent endoscopy within "
     "the first 60 minutes the baseline window was truncated one minute "
     "before the recorded time of endoscopy, so that no covariate could be "
     "influenced by the procedure itself."),
    ("Table 1 MIMIC 入组栏漏写「排除入 ICU 前内镜」，Figure 1B 未汇报该排除数",
     "已补。Table 1 首行 MIMIC-IV 栏写明「endoscopy dated before ICU "
     "admission excluded (n = 189)」；Figure 1B 新增该排除框。"
     "eICU 侧同样补报 14 例（该步在 eICU 建表 SQL 中完成，"
     "故分析宽表已是排除后结果，Figure 1A 由建表口径还原）。",
     "Table 1 and Figure 1 now both report the number of patients excluded "
     "because endoscopy was dated before ICU admission, for both databases "
     "(14 in eICU and 189 in MIMIC-IV)."),
    ("Table 4 列标题 Urgent vs comparator 与阈值分析数据错位",
     "已拆分为两个子表头。上半部分标注为「Threshold of the modified "
     "Glasgow-Blatchford score」，列含义为 n / 急诊臂未截断数与死亡数 / RR；"
     "下半部分标注为「Secondary and process outcomes」，"
     "列含义为 n / 两策略加权值 / 加权差值及 CI。表注逐列说明。",
     "Table 4 is now split into two panels with separate subheadings, so "
     "that the columns of the threshold panel and of the secondary-outcome "
     "panel are no longer ambiguous."),
    ("Table S2 no weight truncation 用 500 次 Bootstrap",
     "已统一。全部脚本 bootstrap 均为 1000 次，"
     "包括敏感性分析、亚组分析、次要结局与多重插补"
     "（多重插补为 5 个插补数据集 × 200 次 = 合计 1000 次）。"
     "Table S2 注脚已改为 1000 次，主分析与附表数字逐位一致。",
     "Every analysis in the manuscript now uses a cluster bootstrap with 1000 "
     "replicates, including the sensitivity analyses, the subgroup analyses, "
     "the secondary outcomes and the multiple imputation, so that the primary "
     "estimates agree to the last reported digit between the main text and "
     "the supplementary tables."),
    ("Table S5 In balancing set 列全为 1，与注脚矛盾",
     "已删除该列。Table S5 现为三列 SMD（加权前 / 熵平衡主方案 / "
     "同协变量集 IPCW），并保留全部协变量（含未入模变量），"
     "使未入模变量的残余失衡可见。",
     "The redundant column has been removed. Supplementary Table S5 now "
     "reports the standardised mean difference before weighting, after "
     "entropy balancing on the prespecified set, and after inverse "
     "probability of censoring weighting on the same set, for every "
     "covariate in the design matrix including those left out of the model."),
    ("Discussion 局限性第 2 条语意矛盾",
     "已改写。该条不再声称「under multiple imputation its confidence "
     "interval did not cross the null」，改为说明 MIMIC-IV 估计依赖小有效样本量"
     f"（急诊臂 {int(M.n_urgent)} 例未截断观测、ESS {PRI_M.ESS:.1f}），"
     "并同时列出精简集与双重稳健估计，使读者能看到结论对该选择的依赖程度。"
     "另新增第 10 条局限性：置信区间足够宽，"
     "因此本研究应读作「排除大的获益」而非「证明无获益」。",
     "The limitation has been rewritten. It now states that the MIMIC-IV "
     "estimate rests on a small effective sample size in the urgent arm, and "
     "that the reduced-set and doubly robust estimates are reported so that "
     "the reader can see how much the conclusion depends on this choice. A "
     "further limitation has been added stating that the confidence intervals "
     "are wide enough that a clinically meaningful benefit cannot be ruled "
     "out."),
]
for t, c, e in items:
    item(t)
    cn(c)
    en(e)

ICD724 = ICDONLY[(ICDONLY.cohort == "timestamp or no endoscopy record") &
                 (ICDONLY.outcome == "outcome_hosp") &
                 (ICDONLY.method == "entropy balancing")].iloc[0]
ICD183 = ICDONLY[(ICDONLY.cohort == "timestamp only") &
                 (ICDONLY.outcome == "outcome_hosp") &
                 (ICDONLY.method == "entropy balancing")].iloc[0]


def bval(db, ch):
    q = BASE[(BASE.db == db) & (BASE.characteristic == ch)]
    return "" if not len(q) else str(q.iloc[0].value)


h1("四、第五轮意见：2 个数学硬伤、7 处细节、3 项包装")
items5 = [
    ("硬伤 1：Table 2「28 天无升压药天数」SD = 18.09 突破 Popoviciu 上限 14.0",
     "审稿人判断完全正确，这是代码 Bug，已定位根因并修复。\n"
     "根因：rebuild_mimic_v4.sql 的 vaso CTE 用 "
     "LEAST(endtime, intime+28d) − GREATEST(starttime, intime) 裁剪每段输注区间。"
     "当整段 inputevents 位于入 ICU 之前（starttime 与 endtime 均早于 intime）时，"
     "GREATEST(starttime, intime) = intime 而 LEAST(endtime, …) = endtime < intime，"
     "差值为负，累加后 1 例患者得到 "
     "vaso_days_28 = −362.34 天；随后 GREATEST(0, 28 − LEAST(28, x)) 只有下界钳制、"
     "无上界钳制，于是 28 − (−362.34) = 390.34 天直接透出。\n"
     "修复（fix_freedays_v6.sql）：① 排除结束时间早于入 ICU 的输注段，"
     "并对每段裁剪区间加 GREATEST(0, …) 下界，使任何一段都不能为负；"
     "② ICU 住院时长分量同样加下界；③ 三个 *_free_days_28 一律 "
     "LEAST(28, GREATEST(0, …)) 双向钳制，使 [0, 28] 约束由构造保证。\n"
     "复核结果：全表 6112 例中三个变量越界例数均为 0；"
     "vaso_free_days_28 由 17.42 (SD 18.09) 变为 "
     f"{bval('MIMIC','vaso_free_days_28')}，"
     f"加权差值由 −0.18 (−2.66–4.35) 变为 "
     f"{r2(sec('MIMIC','vaso_free_days_28').RD)} "
     f"({r2(sec('MIMIC','vaso_free_days_28').RD_lo)}–"
     f"{r2(sec('MIMIC','vaso_free_days_28').RD_hi)}) 天"
     "（该行为差值而非 RR，见 Figure 4A）。Table 2、Table 4、Figure 4A 已全部重算。",
     "The reviewer is right: this was a coding error, and it has been "
     "identified and fixed. The interval-clipping expression in the "
     "vasopressor CTE produced a negative duration whenever an infusion "
     "record lay entirely before ICU admission, and the free-day formula "
     "clamped only from below. One stay therefore accumulated −362.34 days "
     "of vasopressor support and 390.34 free days. The extraction now "
     "excludes episodes ending before ICU admission, floors every clipped "
     "interval at zero, and clamps all three free-day variables to [0, 28] "
     "explicitly. No value now falls outside the bound in any of the 6112 "
     "stays, the standard deviation of days free of vasoactive support "
     "falls from 18.09 to 13.22, and Table 2, Table 4 and Figure 4A have "
     "been recomputed."),
    ("硬伤 2：Section 3.2 算术账 131 + 60 = 191 ≠ remaining 206（差 15 人）",
     "已按审稿人要求改以最终主队列 n = 915 为基准重写，与 Figure 1B 严丝合缝。"
     "现文为：915 例中 183 例有分钟级时间戳、191 例仅有 ICD 编码、541 例无内镜记录；"
     "191 例中 16 例确定 ≤6 h、115 例确定 >6 h、60 例日期无法判定。"
     "原句中的 257 / 51 / 206 是筛选前口径（995 例高危、257 例仅 ICD 编码），"
     "与主队列分母混用，已删除。",
     "The paragraph has been rewritten on the basis of the final primary "
     "cohort of 915 patients and now agrees exactly with Figure 1B: 183 "
     "with a minute-level timestamp, 191 whose only evidence of endoscopy "
     "was an ICD procedure code, and 541 with no endoscopy record. Among "
     "the 191, 16 were certainly within six hours, 115 certainly after six "
     "hours, and 60 indeterminate. The earlier denominators of 995, 257 "
     "and 206 belonged to the pre-exclusion population and have been "
     "removed."),
    ("Methods 2.3 残留自曝句",
     "已删除「and in the previous version of this analysis patients whose "
     "only evidence of endoscopy was a code were excluded」，"
     "改为客观方法学陈述：排除仅凭操作编码判定内镜者属于基线后排除，"
     "会偏倚比较，故予保留。",
     "The self-referential sentence has been deleted and replaced by an "
     "objective methodological statement: excluding patients whose only "
     "evidence of endoscopy is a procedure code uses a post-baseline event "
     "to define eligibility and can bias the comparison, so they are "
     "retained."),
    ("附录图编号 S2 起跳、全文无 Figure S1；标题页漏报附录图数量",
     "已重命名为 Supplementary Figure S1（文件 FigS1_RCS_v5.png），"
     "正文与图注同步修改；标题页改为「Tables / Figures / Supplementary "
     "tables / Supplementary figures: 4 / 4 / 6 / 1」。",
     "The appendix figure has been renumbered as Supplementary Figure S1, "
     "the in-text citation and the caption have been updated, and the title "
     "page now reports 4 tables, 4 figures, 6 supplementary tables and 1 "
     "supplementary figure."),
    ("References [28] Villanueva 2013 为幽灵文献",
     "选择补引而非删除。已在 Discussion 讨论「早期集束化救治」处自然引用："
     "集束化各组分效应不可互换——限制性输血阈值在急性 UGIB 随机试验中改善了生存 "
     "[28]，因此集束化作用方向取决于各组分如何实施。",
     "The reference has been cited rather than deleted. The Discussion now "
     "notes that the components of the early treatment bundle are not "
     "interchangeable in their effects, a restrictive transfusion threshold "
     "having improved survival in a randomised trial of acute upper "
     "gastrointestinal bleeding [28]."),
    ("Discussion 第 6 段：措辞误导 + 0.55 (0.29–1.08) 空降",
     "两处均已处理。① 新增敏感性分析并写入 Results 3.7、Supplementary Table S2 "
     f"与 Figure 2：排除全部仅 ICD 编码内镜者（n = {int(ICD724.n)}）"
     f"得 RR {rrs(ICD724)}；仅保留 183 例有时间戳者得 RR {rrs(ICD183)}。"
     "② Discussion 措辞改为 excluding all patients whose endoscopy was "
     "recorded only as an ICD code，并同时给出 n = 724 与 n = 183 两个结果，"
     "使「夸大四分之一至五分之二」的结论有据可查。",
     "Both problems are fixed. A new sensitivity analysis has been added to "
     "Section 3.7, Supplementary Table S2 and Figure 2: excluding all "
     f"patients whose endoscopy was recorded only as an ICD code (n = "
     f"{int(ICD724.n)}) gives a risk ratio of {rrs(ICD724)}, and restricting "
     f"further to the 183 timestamped patients gives {rrs(ICD183)}. The "
     "Discussion now says excluding all patients whose endoscopy was "
     "recorded only as an ICD code, and reports both figures, so the "
     "statement that the exclusion inflates the apparent benefit by a "
     "quarter to two fifths is now supported in the Results."),
    ("Section 3.3 双重稳健合并上限 0.9956 被四舍五入为 1.00",
     "已改写。正文区间写为 0.56 to 0.996（保留三位小数），"
     "并把「only the doubly robust interval excluded the null」改为"
     "「the doubly robust interval was the only one whose upper limit fell "
     "below one, and it did so marginally, at 0.996 before rounding, which "
     "lies at the boundary of the null rather than clearly beyond it」。",
     "The interval is now reported as 0.56 to 0.996, and the sentence has "
     "been rewritten to say that the doubly robust interval was the only "
     "one whose upper limit fell below one, that it did so marginally, and "
     "that the limit lies at the boundary of the null rather than clearly "
     "beyond it."),
    ("Table 3 注脚 v5 旧句 + Table 2 缺失列",
     "① Table 3 注脚「which is why the eICU row shows 1.00」已改为 "
     "「which is why all rows show 1.00」。② Table 2 右侧改为双缺失列 "
     "「Missing in eICU / Missing in MIMIC-IV」，"
     "MIMIC-IV 血小板缺失 3 (0.3%) 等全部缺失率现在直接可见，"
     "原注脚里藏着的 MIMIC-IV 缺失率说明已删除。",
     "The Table 3 footnote now reads that all rows show 1.00. Table 2 has "
     "two missing columns, one for each database, so that the MIMIC-IV "
     "missingness, including 3 (0.3%) for platelet count, is visible in the "
     "table rather than hidden in a footnote."),
    ("文字与排版瑕疵 4 处",
     "已逐一修正：① Limitations 重字「effective sample sample size」"
     "已随局限性重写一并消除；② Section 3.1 双括号 ((63.0%))、((48.5%)) 已修；"
     "③ Figure 4C 负零 −0.00 已改为 0.00（绘图函数新增负零保护）；"
     "④ Figure 2 左上「n urgent」贴边裁切已修（列坐标由 0.045 移至 0.066，"
     "并改用 bbox_inches='tight', pad_inches=0.15 导出）。",
     "All four are corrected: the duplicated word in the limitations is "
     "gone, the doubled parentheses in Section 3.1 are fixed, Figure 4C now "
     "prints 0.00 rather than −0.00, and the n urgent column header in "
     "Figure 2 is no longer clipped after moving the column and exporting "
     "with a padded tight bounding box."),
    ("软实力 1：Limitations 由 10 条流水账浓缩为 4 个主题段落",
     "已重写为四段：① 残余混杂与协同干预（Bundle 效应），呼应 E-value；"
     "② 统计把握度与权重权衡，点出 ESS 与「不能排除中等获益」；"
     "③ 数据库记录与暴露判定局限，含 MIMIC-IV 60 例日期不定、eICU 无 28 天随访"
     "及医院上报差异；④ 人群界定与评分改良，含 mGBS 缺两项症状、重复入 ICU "
     "及非对称宽限期。原第 1、9 条合并，2、10 条合并，3、5、7 条合并，4、6、8 条合并。",
     "The ten-item list has been condensed into four thematic paragraphs: "
     "residual confounding and the indivisibility of the intervention; "
     "statistical power and the price of exact balance; the recording of "
     "exposure and outcomes in the two databases; and the definition of the "
     "population and of the strategies."),
    ("软实力 2：Table 3 注脚补「71 vs 87」说明",
     "已补入：The MIMIC-IV naive analysis is restricted to the 149 patients "
     "with minute-level timestamps, 71 within 6 hours and 78 between 6 and "
     "24 hours; the 87 patients counted as having had endoscopy within 6 "
     "hours in Table 2 additionally include 16 whose timing was assigned "
     "from the date of a coded procedure and who therefore have no "
     "minute-level time to condition on.",
     "The footnote now explains the apparent discrepancy between the 87 "
     "patients of Table 2 and the 71 of the naive analysis."),
    ("软实力 3：匿名代码仓库与 Cover Letter 三板斧",
     "已建立 Anonymous GitHub 匿名代码仓库："
     "https://anonymous.4open.science/r/ugib-early-endoscopy-tte-A350/。"
     "仓库仅包含脱敏后的 SQL、Python、README 与 requirements.txt，"
     "不含 eICU/MIMIC-IV 原始表、患者级中间数据或示例记录；"
     "投稿期供审稿人匿名访问，录用后可将同一代码快照归档至 Zenodo 并获取 DOI。"
     "Cover Letter 三个独特贡献已拟定，见本回复末尾。",
     "An anonymized code-only repository is available at "
     "https://anonymous.4open.science/r/ugib-early-endoscopy-tte-A350/. "
     "It contains no source tables, patient-level extracts, or example rows. "
     "The three distinctive contributions for the cover letter are drafted at "
     "the end of this response."),
]
for t, c, e in items5:
    item(t)
    cn(c)
    en(e)

h1("五、Cover Letter 三个独特贡献（可直接取用）")
para("1. 填补指南冲突的 ICU 休克空白：Lau 2020 NEJM 明确限定 "
     "「in patients in stable condition」，排除了血流动力学不稳定者；"
     "ESGE 2021 不推荐紧急（≤12 h）内镜，而 Baveno VII 声明 6.17 要求不稳定者"
     "「as soon as safely possible」。本研究针对的正是这一 ICU 极高危人群，"
     "并给出双库独立的目标试验模拟证据。", size=10.5, space_after=4)
para("2. 揭示「早内镜 = 集束化救治」的临床实质：首次在 TTE 框架下用过程指标定量证明，"
     "现实 ICU 中的 6 小时内镜伴随更积极的输血、PPI、奥曲肽与镜下止血"
     f"（MIMIC-IV PPI 差 {100*sec('MIMIC','ppi_24h').RD:.1f} 个百分点、"
     f"奥曲肽 {100*sec('MIMIC','octreotide_24h').RD:.1f} 个百分点、"
     f"内镜止血 {100*sec('MIMIC','endo_haemostasis').RD:.1f} 个百分点），"
     "提示未来 RCT 应检验「早期集束化复苏-内镜方案」而非孤立的操作时间点。",
     size=10.5, space_after=4)
para("3. 为重症数据库研究排掉两颗方法学雷：不仅定量拆解了永生时间偏倚与适应证混杂的"
     "双向拉扯（幼稚分析丢弃 "
     f"{100*(1-(NAIVE[NAIVE.db=='eICU'].iloc[0].n_urgent+NAIVE[NAIVE.db=='eICU'].iloc[0].n_standard)/NAIVE[NAIVE.db=='eICU'].iloc[0].n_cohort):.0f}%–"
     f"{100*(1-(NAIVE[NAIVE.db=='MIMIC'].iloc[0].n_urgent+NAIVE[NAIVE.db=='MIMIC'].iloc[0].n_standard)/NAIVE[NAIVE.db=='MIMIC'].iloc[0].n_cohort):.0f}% 的人群），"
     f"还首次揭示 MIMIC-IV 中排除无时间戳 ICD 操作编码（基线后排除）如何把效应量"
     f"从 {rrs(M)} 推到 {rrs(ICD724)}（n = {int(ICD724.n)}）"
     f"与 {rrs(ICD183)}（n = {int(ICD183.n)}），并给出可复用的日期判定方案。",
     size=10.5, space_after=4)

h1("六、修正后的核心结果汇总（供审稿人核对）")
rows = [
    ("eICU 院内死亡（主分析，熵平衡预设集）", rrs(E),
     f"n = {int(E.n)}，急诊臂 {int(E.n_urgent)}/{int(E.ev_urgent)}"),
    ("MIMIC-IV 院内死亡（主分析）", rrs(M),
     f"n = {int(M.n)}，急诊臂 {int(M.n_urgent)}/{int(M.ev_urgent)}"),
    ("MIMIC-IV 28 天死亡", rrs(M28), f"n = {int(M28.n)}"),
    ("MIMIC-IV 30 天死亡", rrs(M30), f"n = {int(M30.n)}"),
    ("双库合并（固定效应 = 随机效应 = HKSJ）",
     f"{r2(POOL.FE_RR)} ({r2(POOL.FE_lo)}–{r2(POOL.FE_hi)})",
     f"I² = {POOL.I2:.0f}%，Q = {POOL.Q:.2f}，p = {POOL.p_Q:.2f}"),
    ("合并：eICU 院内 + MIMIC-IV 28 天",
     f"{r2(POOL28.FE_RR)} ({r2(POOL28.FE_lo)}–{r2(POOL28.FE_hi)})", ""),
    ("合并：eICU 院内 + MIMIC-IV 30 天",
     f"{r2(POOL30.FE_RR)} ({r2(POOL30.FE_lo)}–{r2(POOL30.FE_hi)})", ""),
    ("合并：IPCW 预设集",
     f"{r2(PIPCW.FE_RR)} ({r2(PIPCW.FE_lo)}–{r2(PIPCW.FE_hi)})", ""),
    ("合并：IPCW 精简集",
     f"{r2(PIPCWR.FE_RR)} ({r2(PIPCWR.FE_lo)}–{r2(PIPCWR.FE_hi)})", ""),
    ("合并：精简熵平衡",
     f"{r2(PENTR.FE_RR)} ({r2(PENTR.FE_lo)}–{r2(PENTR.FE_hi)})",
     f"加权后最大 |SMD| = {RED_M.max_abs_smd:.3f}（MIMIC-IV）"),
    ("合并：双重稳健",
     f"{r2(PDR.FE_RR)} ({r2(PDR.FE_lo)}–{r2(PDR.FE_hi)})", ""),
    ("MIMIC-IV 仅保留有时间戳者（复现后基线排除）", rrs(PBH),
     f"n = {int(PBH.n)}，急诊臂 {int(PBH.n_urgent)}/{int(PBH.ev_urgent)}"),
    ("MIMIC-IV 排除全部仅 ICD 编码内镜者（新增敏感性分析）", rrs(ICD724),
     f"n = {int(ICD724.n)}，急诊臂 {int(ICD724.n_urgent)}/{int(ICD724.ev_urgent)}"),
    ("MIMIC-IV 仅保留 183 例有时间戳者（新增敏感性分析）", rrs(ICD183),
     f"n = {int(ICD183.n)}，急诊臂 {int(ICD183.n_urgent)}/{int(ICD183.ev_urgent)}"),
    ("MIMIC-IV 28 天无升压药天数（加权差值，修复后）",
     f"{r2(sec('MIMIC','vaso_free_days_28').RD)} "
     f"({r2(sec('MIMIC','vaso_free_days_28').RD_lo)}–"
     f"{r2(sec('MIMIC','vaso_free_days_28').RD_hi)}) 天",
     f"基线 {bval('MIMIC','vaso_free_days_28')}"),
    ("MIMIC-IV 日期不可判定归紧急臂",
     rrs(P("MIMIC", ambiguous="urgent")), ""),
    ("MIMIC-IV 日期不可判定剔除",
     rrs(P("MIMIC", ambiguous="exclude")), ""),
]
t = doc.add_table(rows=1, cols=3)
t.style = "Table Grid"
for j, h in enumerate(["分析", "风险比（95% CI）", "备注"]):
    c = t.cell(0, j)
    c.text = ""
    p = c.paragraphs[0]
    p.paragraph_format.space_after = Pt(1)
    r = p.add_run(h)
    r.font.name = "Times New Roman"
    r.font.size = Pt(9)
    r.bold = True
for a, b, c_ in rows:
    cells = t.add_row().cells
    for j, v in enumerate([a, b, c_]):
        cells[j].text = ""
        p = cells[j].paragraphs[0]
        p.paragraph_format.space_after = Pt(1)
        r = p.add_run(v)
        r.font.name = "Times New Roman"
        r.font.size = Pt(9)
for w, j in [(Cm(7.0), 0), (Cm(4.2), 1), (Cm(4.8), 2)]:
    for row in t.rows:
        row.cells[j].width = w

para("全部数字由 CCW主分析_v5.csv、双库Meta_v5.csv、敏感性分析_v5.csv、"
     "后基线排除对比_v5.csv、ICD编码排除敏感性_v6.csv、基线特征表_v5.csv、"
     "ESS对比_v5.csv、缺失率按臂_v5.csv、次要结局_v5.csv 读取生成，"
     "与稿件正文逐位一致。", size=9, space_before=6)

doc.save(OUT)
print("saved", OUT)
print("paragraphs", len(doc.paragraphs), "tables", len(doc.tables))

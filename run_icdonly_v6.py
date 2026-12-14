# -*- coding: utf-8 -*-
"""Sensitivity analysis requested in the fifth review round.

Exclude every MIMIC-IV patient whose only evidence of endoscopy is an ICD
procedure code (definitely_late, definitely_early and ambiguous), keeping
patients with a minute-level timestamp and patients with no endoscopy
record at all.  This is the cohort that remains when the post-baseline
exclusion is applied in the form used by most published analyses, and it
is the estimate quoted in the Discussion.

Also re-runs the timestamp-only restriction on the corrected free-day
table, so that the two figures quoted in the Discussion come from one
script and one data version.
"""
import warnings
warnings.filterwarnings("ignore")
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
print("eligible high-risk cohort:", len(elig), flush=True)
print(elig.icd_class.value_counts().to_string(), flush=True)

cohorts = [
    ("timestamp or no endoscopy record",
     elig[elig.icd_class.isin(["timestamp", "none"])].copy()),
    ("timestamp only", elig[elig.icd_class == "timestamp"].copy()),
]

rows = []
for label, sub in cohorts:
    print(f"\n=== {label}: n = {len(sub)} ===", flush=True)
    for outcome in ["outcome_hosp", "outcome_28d", "outcome_30d"]:
        long = L.build_ccw(sub, variant="strategy", outcome=outcome)
        for method, kw in [("entropy balancing",
                            dict(method="entropy", entropy_cols=sp["prim"])),
                           ("IPCW, prespecified set",
                            dict(method="ipcw", ipcw_cols=sp["prim"]))]:
            est = L.effects(long, sp["cont"], sp["cats"], **kw)
            if est is None:
                print("no estimate", outcome, method, flush=True)
                continue
            boot = L.bootstrap(long, sp["cont"], sp["cats"], sp["clus"],
                               B=B, **kw)
            if len(boot) < 50:
                print("few bootstrap", outcome, method, flush=True)
                continue
            r = L.summarise(est, boot, f"{label} | {outcome} | {method}")
            r.update({"cohort": label, "outcome": outcome, "method": method,
                      "n": len(sub),
                      "n_urgent": int(((long.arm == "urgent") &
                                       (long.censored == 0)).sum()),
                      "n_standard": int(((long.arm == "standard") &
                                          (long.censored == 0)).sum()),
                      "ev_urgent": int(long[(long.arm == "urgent") &
                                            (long.censored == 0)].event.sum()),
                      "ev_standard": int(long[(long.arm == "standard") &
                                              (long.censored == 0)].event.sum())})
            rows.append(r)
            print(f"{r['analysis']:78s} RR {r['RR']} ({r['RR_lo']}-{r['RR_hi']}) "
                  f"urgent={r['n_urgent']}/{r['ev_urgent']}", flush=True)

out = pd.DataFrame(rows)
out.to_csv(D + r"\ICD编码排除敏感性_v6.csv", index=False, encoding="utf-8-sig")
print(out[["cohort", "outcome", "method", "n", "n_urgent", "ev_urgent",
           "RR", "RR_lo", "RR_hi"]].to_string(index=False))
print("saved")

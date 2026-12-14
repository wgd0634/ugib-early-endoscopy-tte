# Urgent endoscopy for high-risk acute upper GI bleeding: target trial emulation

An anonymised, code-only repository for the target trial emulation comparing
endoscopy within 6 hours with no endoscopy within 6 hours in critically ill
adults with high-risk acute upper gastrointestinal bleeding.

## Scope and data protection

This repository contains **code and documentation only**. It contains no
source tables, no patient-level extracts, no intermediate CSV or Parquet
files, no example patient rows, and no database passwords.

The analyses use two credentialed PhysioNet resources:

- eICU Collaborative Research Database: https://eicu-crd.mit.edu/
- MIMIC-IV, version 3.1: https://physionet.org/content/mimiciv/3.1/

Users must independently complete the required training, sign the data use
agreements, and obtain authorised access before running the extraction code.
Do not commit or upload any file exported from either database.

## Environment

- PostgreSQL 18 with `psql`
- Python 3.13
- eICU tables in the `public` schema of a local database named `eicu`
- MIMIC-IV tables in the standard `mimiciv_hosp`, `mimiciv_icu`, and
  `mimiciv_derived` schemas of a local database named `mimiciv`
- Sufficient local storage and memory for cohort construction and bootstrap
  analyses

Install the Python dependencies:

```sh
python -m pip install -r requirements.txt
```

Run all commands from the repository root. Supply database credentials through
your operating system or PostgreSQL configuration; no credentials are stored
in this repository. For example, set the `PGPASSWORD` environment variable in
the current shell and invoke `psql` with the appropriate host, port, user, and
database name. Never upload a shell history or configuration file containing
the password.

## Reproduction order

### 1. Build the analysis tables

The SQL files are intentionally kept separate so that each stage can be
inspected. They create or replace the study-specific schemas listed below.

MIMIC-IV:

1. `mimic_feasibility.sql` — creates `ugib_mimic` and the eligible stay list.
2. `rebuild_mimic_v3_p1.sql` — creates `ugib3m` baseline components.
3. `rebuild_mimic_v3_p2.sql` — assembles the v3 table.
4. `rebuild_mimic_v4.sql` — creates `ugib4m`, including process and organ
   support variables.
5. `fix_freedays_v6.sql` — corrects interval clipping and constrains all
   28-day support-free variables to the mathematically valid [0, 28] range.
6. `rebuild_mimic_v5.sql` — creates `ugib5m`, applies the coded-procedure
   date algorithm, aligns mortality origins, and writes `mimic_wide_v5.csv`.

eICU:

1. `rebuild_eicu_v3_p1.sql` — creates `ugib3` baseline components.
2. `rebuild_eicu_v3_p2.sql` — assembles the v3 table.
3. `rebuild_eicu_v4.sql` — creates `ugib4`, adds process and outcome
   variables, and writes `eicu_wide_v4.csv`.

The SQL `\copy` commands use relative output paths. The two CSV files are
patient-level extracts generated locally for analysis and **must not be
uploaded to GitHub, Anonymous GitHub, Zenodo, or any other repository**.

### 2. Run the analyses

Run `ccw_v5_lib.py` only as an imported library, not as a standalone script.
The main analysis entry points are:

1. `run_primary_v5.py`
2. `run_sensitivity_v5.py`
3. `run_subgroups_v5.py`
4. `run_secondary_v5.py`
5. `make_baseline_v5.py`
6. `run_naive_meta_v5.py`
7. `run_mice_v5.py`
8. `run_postbaseline_v5.py`
9. `run_ess_v5.py`
10. `run_missing_v5.py`
11. `run_icdonly_v6.py`
12. `run_rcs_v5.py`
13. `make_figs_v5.py`

The scripts create result tables and figures in the working directory. The
cluster bootstrap uses 1000 replicates; the multiple-imputation analysis uses
five imputations with 200 bootstrap replicates per imputation. Random seeds
are specified in the scripts.

### 3. Rebuild the manuscript and response documents (optional)

`gen_manuscript_v6.py` and `gen_response_v6.py` assemble the Word documents
from the locally generated result tables. They require the analysis outputs
to be present and are not needed to reproduce the statistical estimates.

## Key design choices

- High-risk threshold: modified Glasgow-Blatchford score of 12 or greater.
- Time zero: ICU admission.
- Strategies: endoscopy within 360 minutes versus no endoscopy within 360
  minutes, with a symmetric grace period.
- Primary estimator: entropy balancing on the prespecified covariate set.
- MIMIC-IV patients whose only endoscopy evidence is an ICD procedure code
  are retained. The procedure date is compared with ICU admission to classify
  the exposure as certainly early, certainly late, or indeterminate; the
  primary analysis assigns indeterminate cases to the comparator strategy,
  with alternative classifications and post-baseline exclusions examined in
  sensitivity analyses.
- eICU stays with endoscopy recorded before ICU admission are excluded, with
  a symmetric eligibility rule in MIMIC-IV based on coded procedure dates.

## Reporting

The manuscript follows the TARGET statement for transparent reporting of
observational studies emulating a target trial. During peer review, the code is
shared through an Anonymous GitHub link. After acceptance, the corresponding
GitHub release can be archived on Zenodo and assigned a DOI.

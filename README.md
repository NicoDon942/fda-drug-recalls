# Why are drugs recalled in the United States?

**An analysis of FDA drug recall reports (openFDA drug enforcement), 2012–2026**

> Which quality failures lead to FDA drug recalls, and how have they changed over time?

This project combines data engineering on Google Cloud with a domain-driven analysis of drug recalls. It was built by an analytical chemist with 20+ years of experience in pharmaceutical quality control and quality assurance (GMP), who brings that expertise to the classification and interpretation of recall causes.


**Interactive dashboard:** [FDA Drug Recalls Dashboard (Data Studio)](https://datastudio.google.com/reporting/2836d29b-87cb-4cde-8f14-088656010296) – overview, trends by cause family, firms and Swiss groups.

[![Dashboard overview](figures/dashboard_overview.png)](https://datastudio.google.com/reporting/2836d29b-87cb-4cde-8f14-088656010296)

---

## Table of contents

1. [Research question](#research-question)
2. [Data source](#data-source)
3. [Architecture](#architecture)
4. [Project structure](#project-structure)
5. [How to run](#how-to-run)
6. [Methodology](#methodology)
7. [Results](#results)
8. [Limitations](#limitations)
9. [Next steps](#next-steps)

---

## Research question

**Why are drugs recalled in the United States? Which quality failures lead to FDA drug recalls, and how have they changed over time?**

Sub-questions:

1. **Main causes** – classification of the free-text field `reason_for_recall` into quality failure categories.
2. **Causes and severity** – link between causes and FDA recall classes (Class I / II / III).
3. **Evolution over time** – e.g. impurities after the 2018 nitrosamine crisis.
4. **Firms and countries** – with a Swiss angle.

---

## Data source

| | |
|---|---|
| Source | [openFDA drug enforcement API](https://open.fda.gov/apis/drug/enforcement/) (FDA Recall Enterprise System) |
| Coverage | June 2012 – today (reports before June 2012 are not available in the API) |
| Volume | ~18,200 rows (recalled products) for ~4,800 recall events (December 2026) |
| Update frequency | Weekly |

**Unit of analysis.** One row of the API is one recalled *product*, not one recall *event*: a single event can contain hundreds of products (e.g. a compounding pharmacy recalling all its products at once). Counting rows instead of events can be highly misleading – one firm accounts for 471 rows but only 2 recall events. **Events are therefore the main unit of analysis**; rows are used only to count the number of products affected.

**FDA recall classes** (21 CFR 7.3) – Class I is the most serious:

| Class | FDA definition |
|---|---|
| Class I | Reasonable probability that use of the product will cause serious adverse health consequences or death |
| Class II | Use may cause temporary or medically reversible adverse health consequences, or the probability of serious consequences is remote |
| Class III | Use is not likely to cause adverse health consequences |

> openFDA states that all results should be assumed unvalidated. This project does not provide medical advice.

---

## Architecture

```
openFDA API
   │
   │  src/extract.py ─────► Cloud Storage  raw/        (bronze: raw JSON, archived by source version)
   │
   │  src/clean.py ───────► Cloud Storage  processed/  ─►  BigQuery  recalls             (silver)
   │
   │  src/build_gold.py ──► Cloud Storage  gold/       ─►  BigQuery  recalls_classified  (gold)
   │
   └  sql/*.sql (views) ──► BigQuery  events, event_causes                               (gold)

        Automated every week with GitHub Actions
```

| Layer | Content | Where |
|---|---|---|
| **Bronze** | Raw JSON as returned by the API, one file per source version (`last_updated` date in the file name) | Cloud Storage `raw/` |
| **Silver** | Cleaned data: real missing values, typed dates, normalised text | Cloud Storage `processed/` + BigQuery table `recalls` |
| **Gold** | Recall causes classified; analysis views (one row per event, one row per event × cause) | BigQuery table `recalls_classified`, views `events` and `event_causes` |

**Technical choices**

- **Google Cloud, region `europe-west6` (Zurich)** – Cloud Storage and BigQuery in the same region (required for direct loading from the bucket into BigQuery).
- **Least privilege** – a dedicated service account (`fda-pipeline`) with only three roles: Storage Object Admin, BigQuery Data Editor, BigQuery Job User.
- **Idempotent pipeline** – re-running it creates no duplicates: the raw file name depends on the source version, and BigQuery tables are replaced at each load. This makes a simple weekly schedule reliable without a complex monitoring mechanism.
- **Traceability** – each source version is archived, and the gold table stores both the source update date (`source_last_updated`) and the load timestamp (`loaded_at`).
- **Cost** – the project stays within the free tiers of BigQuery; storage costs a fraction of a cent per month. A budget alert is set on the billing account.
- **Bounded storage** – each raw file is a full snapshot of the source, so older versions add no new recalls. Raw files older than 180 days are deleted automatically (Cloud Storage lifecycle rule), which keeps about six months of source versions (~600 MB).

---

## Project structure

```
fda-drug-recalls/
├── .github/workflows/
│   └── pipeline.yml          # weekly GitHub Actions workflow (extract → clean → gold)
├── figures/                  # charts exported by the analysis notebook
├── notebooks/
│   ├── 01_data_overview.ipynb        # raw data checks, events vs rows, consistency of class and reason
│   ├── 02_data_cleaning.ipynb        # effect of each cleaning step
│   ├── 03_cause_classification.ipynb # building, checking and validating the cause classification
│   └── 04_analysis.ipynb             # analysis: causes, severity, trends, firms
├── notes/
│   └── api_exploration.md    # API exploration log, data quality issues, decisions
├── sql/
│   ├── events.sql            # view: one row per recall event
│   └── event_causes.sql      # view: one row per event × cause family
├── src/
│   ├── extract.py            # download all records from the openFDA API (bronze)
│   ├── clean.py              # cleaning pipeline (silver)
│   ├── classify.py           # keyword-based classification of recall causes
│   ├── build_gold.py         # classification + load into BigQuery (gold)
│   ├── gcp.py                # helpers for Cloud Storage and BigQuery
│   └── check_gcp.py          # connection check
├── requirements.txt
└── .gitignore                # data/, credentials/ and .env are never versioned
```

Data files (`data/`) are not versioned: they are regenerated by the scripts.

---

## How to run

### 1. Prerequisites

- Python 3.11 (e.g. a conda environment)
- A Google Cloud project with:
  - a Cloud Storage bucket and a BigQuery dataset **in the same region**;
  - a service account with the roles *Storage Object Admin*, *BigQuery Data Editor* and *BigQuery Job User*, and a JSON key.

### 2. Installation

```bash
git clone https://github.com/NicoDon942/fda-drug-recalls.git
cd fda-drug-recalls
conda create -n fda-recalls python=3.11
conda activate fda-recalls
pip install -r requirements.txt
```

### 3. Configuration

Save the service account key as `credentials/gcp-key.json` and create a `.env` file at the project root:

```
GOOGLE_APPLICATION_CREDENTIALS=credentials/gcp-key.json
GCP_PROJECT_ID=<your-project-id>
GCS_BUCKET=<your-bucket-name>
BQ_DATASET=<your-dataset>
```

Both are listed in `.gitignore` and must never be committed. Check the connection:

```bash
python -m src.check_gcp
```

### 4. Run the pipeline

From the project root:

```bash
python -m src.extract      # bronze: download the raw data
python -m src.clean        # silver: clean and load into BigQuery
python -m src.build_gold   # gold: classify causes and load into BigQuery
```

The scripts are run as modules (`python -m src.<script>`) so that they can import each other from the `src` package.

### 5. Create the views (once)

Run the content of `sql/events.sql` and `sql/event_causes.sql` in the BigQuery console. Views always reflect the latest load: they only need to be re-created if their definition changes.

### 6. Automation

The workflow `.github/workflows/pipeline.yml` runs the three scripts every week (and can be triggered manually from the *Actions* tab). It needs, in the repository settings (*Secrets and variables → Actions*):

- secret `GCP_SA_KEY`: the content of the service account JSON key;
- variables `GCP_PROJECT_ID`, `GCS_BUCKET`, `BQ_DATASET`.

---

## Methodology

### Cleaning

- Disguised missing values (`""`, `"N/A"`) replaced with real missing values.
- Unused columns dropped (`more_code_info` – almost empty –, address fields).
- Dates converted from text (`YYYYMMDD`) to dates; consistency checks (no recall reported before its initiation date).
- Firm names normalised (case, punctuation, legal suffixes): 1,694 → 1,495 distinct firms (e.g. "Sandoz Inc", "Sandoz Incorporated" and "Sandoz, Inc" → "sandoz").

### Cause classification

`reason_for_recall` is free text (~4,300 distinct texts for ~4,800 events), so causes are classified with keyword rules (`src/classify.py`), in two levels: **12 cause families** and **37 subcategories**.

- **A specific FDA prefix decides** (e.g. "Lack of Assurance of Sterility:"); the full text is searched only when the prefix is vague or missing (e.g. "CGMP Deviations:", "Failed Stability Specifications").
- **Rules are applied in priority order** (first match wins), so that one reason text receives exactly one category. An event can still have several cause families when its products were recalled for different reasons (~1% of events).
- **Classification follows the observed defect as worded by the FDA**, not a presumed root cause. A few borderline cases may be misclassified at the source (e.g. a residual solvent – an ICH Q3C impurity – reported as "Chemical Contamination"); they are kept as reported.
- **Impurities vs chemical contamination**: impurities are substances related to the product itself and controlled by specification limits (related substances, degradation products, residual solvents, nitrosamines – ICH Q3A/B/C/D, M7); chemical contamination covers foreign substances not expected in the normal process (e.g. benzene, methanol, packaging leachables).
- **Stability** is treated as a context, not a defect: when the failed test is stated (dissolution, assay, impurities…), the recall is classified under that test.

**Coverage and validation**

- 0.4% of events remain unclassified.
- Manual validation on 50 random events (first version of the rules): **94% correct at family level** (95% CI ≈ 84–98%), 92% at subcategory level. The errors found were corrected afterwards.

### Severity at event level

Classification is assessed by the FDA **per product**. When rows are aggregated (event, or event × cause family), the **most severe class** is kept.

### Swiss angle

The `country` field is the country of the recalling firm, often a US subsidiary: Sandoz (a Swiss group) appears in 59 rows, all under "United States". Swiss exposure is therefore measured through a manual firm → parent group mapping, with two rules:

- firms are mapped to their **current** parent group (e.g. Sandoz recalls before the 2023 spin-off are attributed to Sandoz, not Novartis);
- a group is considered Swiss if its **headquarters are in Switzerland at the date of the analysis**.

Firm names were searched with `LIKE` patterns, then mapped with exact names:

| Group | Firms in the data |
|---|---|
| Sandoz | Sandoz; Fougera Pharmaceuticals (acquired by Sandoz in 2012) |
| Novartis | Novartis Pharmaceuticals |
| Roche | Genentech; F. Hoffmann-La Roche |
| Ferring | Ferring Pharmaceuticals |
| Alcon | Alcon Research (independent since 2019, Geneva) |
| Galderma | Galderma Laboratories (Zug) |

*Novartis Consumer Health* is excluded: the business is now part of Haleon, a British group. This is a direct consequence of the "current parent group" rule.

---

## Results

All figures are based on the source version of **2026-12-09** (4,777 recall events). Queries, checks and detailed findings are in [`notebooks/04_analysis.ipynb`](notebooks/04_analysis.ipynb).

### 1. Main causes

![Recall events by cause family](figures/causes_by_family.png)

- No single cause dominates. The three most frequent families are close: *Sterility & microbiology* (15.3% of events), *Impurities & degradation* (14.4%) and *Labeling & mix-ups* (13.8%); six families each account for 10% or more of events.
- Sterility recalls are mostly about a lack of sterility assurance, not a proven contamination.
- Fewer than 0.5% of events remain unclassified.

### 2. Causes and severity

![Recall severity by cause family](figures/severity_by_family.png)

- Counted by event rather than by product, the share of Class I recalls rises from 9.7% to 14.0%, and Class III from 9.5% to 24.0%: large multi-product recalls are mostly Class II.
- Only three cause families exceed the overall share of Class I events (14%): *Regulatory* (72.6%), *Contamination (non-microbial)* (30.4%) and *Sterility & microbiology* (17.1%).
- *Regulatory* Class I events are mostly **tainted products sold as dietary supplements** with undeclared active ingredients: sexual enhancement products (sildenafil, tadalafil and analogues: 51% of these events) and weight-loss products (sibutramine, phenolphthalein: 21%). They reflect fraud rather than quality failures in the pharmaceutical industry.
- *Impurities & degradation* (0.3%) and *GMP & process controls* (0.2%) almost never lead to Class I recalls. Even nitrosamines are classified as Class II: their risk is long-term, at low exposure levels, rather than an immediate danger.

### 3. Trends over time (2013–2025)

![Recall events per year](figures/events_per_year.png)

The total volume of recall events is stable (281 to 370 events per year, mean 325), but its composition changes:

![Recall events per year by cause family](figures/events_per_year_by_family.png)

- *Impurities & degradation* shows the only clear trend.
- *GMP & process controls* increased (about 10 events per year before 2016, 35–45 afterwards), while *Regulatory* and *Physicochemical & dosage form tests* decreased.

![Nitrosamine waves](figures/nitrosamines_per_year.png)

The peaks in impurities are entirely explained by **two nitrosamine waves**:

- **2018–2020** (no nitrosamine recall before 2018; peak of 48 events in 2019): small nitrosamines such as NDMA, NDEA and NMBA (sartans, ranitidine, metformin);
- **2024–2025**: all 58 events concern **nitrosamine drug substance-related impurities (NDSRIs)**, led by N-nitroso-duloxetine (about 40% of these events), after the FDA set acceptable intake limits in 2023.

Crises are amplified by a **cascade effect**: when a drug is recalled, repackagers and distributors issue their own recalls for the lots they handled.

### 4. Firms and countries

- **Countries:** 95.2% of recall events are initiated by US-based firms. Foreign manufacturers usually recall through a US subsidiary or distributor (e.g. "Aurobindo Pharma USA"), so this field says little about where drugs are made.
- **Firms:** the top 15 is dominated by large generic manufacturers (Teva, Sun, Lupin, Dr. Reddy's…) and sterile injectable specialists (Hospira, Pfizer, Baxter, Fresenius Kabi…), and includes one repackager (American Health Packaging).

**Swiss groups**

| Group | Events | Class I |
|---|---:|---:|
| Sandoz | 52 | 3 |
| Novartis | 13 | 3 |
| Roche | 11 | 2 |
| Ferring | 9 | 1 |
| Alcon | 3 | 1 |
| Galderma | 2 | 0 |
| **Total** | **90** | **10** |

![Cause profile: Swiss groups vs all firms](figures/swiss_vs_all_causes.png)

- Swiss groups account for 90 recall events (1.9% of all events), more than half of them for Sandoz.
- 11% of these events are Class I, vs. 14% for all events: given the small number of events, this difference is not meaningful.
- Their cause profile is broadly similar to that of all firms, with two families absent: *Regulatory* (expected, since these groups do not sell tainted supplements) and *GMP & process controls* (observed, not explained).

---

## Limitations

**Data**

- **Source:** openFDA data are unvalidated; reports before June 2012 are not available.
- **Time coverage:** trends use full years 2013–2025 only. 2025 may be slightly underestimated: a recall initiated late in 2025 may only appear in FDA reports in 2026 or later.
- **Unspecified GMP deviations:** ~8% of events are reported as "CGMP Deviations" without any detail on the defect.
- **Source availability lag:** a new weekly version can appear in the API several days after its official date.

**Method**

- **Keyword classification:** one category per reason text; a text describing two causes keeps only one. Validated on a sample of 50 events (94% correct at family level), not on the full dataset.
- **Event counts:** one quality problem can generate many events (cascade effect through repackagers and distributors), which inflates crises.

**Firms and countries**

- **Country:** the country of the recalling firm is not the country of manufacture.
- **Portfolio size:** the number of recalls also reflects how many products a firm markets in the US. This information is not available in the API, so firm rankings say nothing about relative quality.
- **Entity vs group:** the firm ranking is at the legal-entity level (e.g. Hospira and Pfizer are counted separately, although Hospira has been part of Pfizer since 2015). Groups are mapped only for the Swiss angle.
- **Current parent group:** past recalls are attributed to today's owner, which can differ from the owner at the time of the recall.
- **Small numbers:** Swiss groups total 90 events; shares per group are not interpretable and no statistical test was performed.

**Technical**

- **Security:** authentication uses a service account key stored as a GitHub secret. Workload Identity Federation would avoid long-lived keys.

---

## Next steps

- Optional: predict the recall class from the reason text (e.g. TF-IDF + logistic regression).
- Separate project: FDA inspections and Form 483 observations.

---

## Author

**Nicolas Donnier** – Analytical chemist (Geneva, Switzerland) adding data analytics to 20+ years of experience in pharmaceutical QC/QA.

GitHub: [NicoDon942](https://github.com/NicoDon942)

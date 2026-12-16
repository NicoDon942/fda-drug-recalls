# openFDA Drug Enforcement – API exploration

Exploration date: 2026-12-09 (API `last_updated`: 2026-12-02)
Endpoint: `https://api.fda.gov/drug/enforcement.json`

## Observations

### Volume and unit of analysis
- 18,205 rows in total.
- 4,775 unique events (~3.8 rows per event).
- One row = one recalled **product** (`recall_number`), not one recall event.
- One event (`event_id`) can contain many rows: e.g. event 72241 (compounding
  pharmacy, Peoria IL) = 39 rows with identical reason, class and dates; only
  product, quantity and lot codes differ.
- Extreme case: Attix Pharmaceuticals (Canada) = 471 rows but only 2 events
  (470 rows in event 70452: penicillin cross-contamination, all lots repackaged
  2012–2015; 1 row in event 74361: manufacturer not registered with FDA).

### Time coverage
- `report_date` ranges from 2012-06-20 to 2026-12-02 → pre-June 2012 reports are
  not in the API.
- `report_date` = weekly Enforcement Report publication date (always a Wednesday),
  not the date of the problem. `recall_initiation_date` reflects the start of the
  recall (Attix: initiated 2014-11-14, reported 2015-04-29).
- 2012 and 2026 are incomplete years.
- Large isolated peaks (e.g. 480 rows on 2015-04-29, 477 on 2019-03-20) are
  driven by single multi-product events.

### Severity (`classification`, row level)
| Class | Rows | Share |
|---|---|---|
| Class I | 1,765 | ~10% |
| Class II | 14,714 | ~81% |
| Class III | 1,725 | ~9% |
| Not Yet Classified | 1 | – |

#### FDA recall classes (21 CFR 7.3) – Class I is the most serious
| Class | FDA definition | Typical example |
|---|---|---|
| Class I | Reasonable probability that use of the product will cause serious adverse health consequences or death | Non-sterile injectable, wrong active ingredient |
| Class II | Use may cause temporary or medically reversible adverse health consequences, or the probability of serious consequences is remote | Out-of-specification impurity, failed dissolution |
| Class III | Use is not likely to cause adverse health consequences | Minor labelling defect, regulatory issue (e.g. Attix event 74361) |

### Country (`country`, row level)
- United States: 17,090 rows (~94%); Canada 574; India 301; China 87; Mexico 43.
- All of Europe: 34 rows (Germany 15, Spain 13, Switzerland 3, Croatia 2,
  Ireland 2, UK 2).
- Canada is dominated by Attix Pharmaceuticals (471 of 574 rows).
- `country` = country of the **recalling firm**, often a US subsidiary.

### Reason for recall (`reason_for_recall`)
- Free text, often with a prefix before ":" or ";" (e.g. "Lack of Assurance of
  Sterility:", "CGMP Deviations:").
- Prefix alone is not enough: nitrosamine recalls are filed under "CGMP
  Deviations".
- Some reasons are regulatory, not quality failures (e.g. "manufacturer is Not
  Registered with the FDA").

### Nitrosamines – two waves
| Search term | Rows | Period | Peaks |
|---|---|---|---|
| NDEA | 74 | Nov 2018 – Mar 2019 | Dec 2018, Mar 2019 |
| NDMA | 137 | Sep 2018 – Mar 2023 | Nov 2019, Jul 2020 |
| NMBA | 64 | Mar 2019 – May 2021 | Jul 2019 |
| "N-nitroso" | 197 | Mar 2019 – Nov 2026 | Jul 2019, Dec 2024, Nov 2025 |
| nitrosamine | 35 | Jul 2024 – Jun 2026 | none |

- Wave 1 (2018–2021): small nitrosamines (NDMA, NDEA, NMBA).
- Wave 2 (2024–2026): NDSRIs ("N-nitroso-[drug]", "Nitrosamine Drug Substance
  Related Impurity").
- Terms overlap (NMBA = N-nitroso-N-methyl-4-aminobutyric acid) → counts cannot
  be summed; deduplication needed.
- Molecules behind NDMA (openfda only): metformin, ranitidine, nizatidine.

### `openfda` section
- Often empty. Only 27 of 137 NDMA rows have `openfda.generic_name`.
- Valsartan does not appear via `openfda` → search `product_description` instead.
- When filled, useful fields: `application_number` (ANDA = generic, NDA = brand,
  BLA = biologic), `route`, `pharm_class_epc`, `manufacturer_name`.

### Product types
- The dataset mixes finished drugs and bulk APIs (e.g. Attix: active
  pharmaceutical ingredients in bags/drums for compounding pharmacies).
- Compounding pharmacies often recall all their products at once.

## Data quality issues
- Dates stored as text `YYYYMMDD` → converted to datetime (`clean.py`).
- Missing values in several forms: `""`, `"N/A"`, `{}` (empty `openfda`) → `""` and `"N/A"` replaced with real missing values (`clean.py`).
- `recalling_firm` spelling variants: e.g. "Sandoz Inc" (31), "Sandoz
  Incorporated" (16), "Sandoz, Inc" (12) → normalised in `firm_norm` (`clean.py`): 1,694 → 1,495 firms.
- `reason_for_recall` prefix not standardised: case ("CGMP" / "cGMP"),
  singular/plural, separator ":" or ";".
- `event_id` is text in records but returned as a number in count queries →
  kept as text.
- `product_quantity` is free text ("720 vials", "N/A") → not usable as a number.
- `more_code_info` is almost empty (2 rows with content), missing values spread over all years → column dropped.
- Country names in ISO style ("Korea (the Republic of)").
- One row with an empty country.
- 3,359 rows without termination_date: 2,935 Ongoing and 423 Completed (expected: FDA termination not yet issued), 1 Terminated (inconsistency).
- Limitation of firm name normalisation: legal suffixes (Inc, LLC, Ltd, Corp…) are removed only at the end of the name. "USA" is kept on purpose, as it identifies a US subsidiary. As a result, names such as "Glenmark Pharmaceuticals Inc., USA" become "glenmark pharmaceuticals inc usa" and are not merged with other spellings of the same firm. Such cases will be handled in the manual firm → parent group mapping.
- 597 rows (~3%) have a classification date after the report date (median delay 6 days, max 603), only from 2017 onwards: likely an administrative practice change; no impact (`center_classification_date` not used as time axis).
- Encoding artefacts in source text (e.g. "TikosynÂ¿" instead of "Tikosyn®").
- Typos in reason_for_recall, including category prefixes (e.g. "Foriegn" instead of "Foreign") → keyword classification must handle common misspellings.
- Dates loaded into BigQuery as TIMESTAMP (from pandas datetime64) → convert to DATE in the gold layer.

## API tips
- Use quotes for multi-word or hyphenated terms: `"N-nitroso"` = 197 rows,
  without quotes = 463 (false matches).
- `.exact` works on text fields (`recalling_firm.exact`, `country.exact`),
  not on identifiers (`count=event_id`).
- "Nothing to count" → check `.exact`; "No matches found" → check the URL.

## Decisions
- Firms are mapped to their **current** parent group (e.g. Sandoz recalls before
  the 2023 spin-off are attributed to Sandoz, not Novartis). → README
- A group is considered **Swiss** if its headquarters are in Switzerland at the
  date of the analysis. → README
- The single "Not Yet Classified" row will be excluded from severity analyses.
- When aggregating rows (event or event × cause category), keep the most severe class (classification is assessed per product, see notebook 01).
- Unit of analysis: event (event_id) for causes and trends (4,775 events); row for the number of products affected. Reason and class do differ within some events (181 and 89 events) → see notebook 01.
- event_id kept as text
- Time axis for trends: recall_initiation_date (when the firm started the recall), not report_date. Full years only (2013–2025) to avoid partial years at both ends.

## Open questions
- Which date as time axis: `recall_initiation_date` or `report_date`? Note: `recall_initiation_date` starts in 2006 (recalls initiated before mid-2012 but reported later) → years before 2013 are incomplete with this date.
- Separate compounding pharmacies and bulk APIs from finished-drug manufacturers?
- Can the manufacturing site/country be extracted from `product_description`
  ("Manufactured by: …")?
- How to treat regulatory (non-quality) reasons?
- How to count multi-cause events (one primary cause vs event × cause category pairs)?
- Classify by observed defect (e.g. "visible particulates") rather than root cause (e.g. "glass defect"): reason_for_recall usually describes what was found, rarely the investigation outcome.
-Source availability lag: version dated 2026-12-09 was not available on 2026-12-11 but was on 2026-12-15. Consider moving the weekly run from Thursday to Monday/Tuesday.

## For the README
- *The `country` field reflects the recalling firm, often a US subsidiary.
  Sandoz (Swiss group) appears 59 times, all under "United States". Swiss
  exposure is therefore measured through a manual firm → parent group mapping.*
- *openFDA states that all results should be assumed unvalidated.*
- *Counting rows instead of events can be highly misleading: Attix
  Pharmaceuticals accounts for 471 rows but only 2 recall events.*
- *Impurities & degradation: substances related to the product itself and controlled by specification limits (related substances, degradation products, residual solvents, elemental impurities, nitrosamines – ICH Q3A/B/C/D, M7). Chemical contamination: foreign substances not expected in the normal manufacturing process (e.g. cleaning agents, benzene, methanol, packaging leachables).*
- *Cause categories follow the FDA wording in `reason_for_recall`. A few borderline cases may be misclassified at the source (e.g. a residual solvent – an ICH Q3C impurity – reported as "Chemical Contamination"); they are kept as reported.*

## Data extraction
- Raw extract: 18,205 rows, ~24 MB JSON, source last_updated 2026-12-02, 20 API requests.


## Data cleaning
- Processed file: `data/processed/drug_enforcement_clean.parquet`, 18,205 rows × 22 columns (`openfda` excluded for now), produced by `src/clean.py`.
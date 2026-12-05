# Real Estate Sales Intelligence & Analytics

An end-to-end, reproducible analytics project built **only** on the provided *Real Estate Sales Sample Database (100k, v4)*:
raw CSV → data-quality assessment → cleaning → SQLite database → SQL KPIs → EDA & BI charts → Excel / Markdown reports → an honestly evaluated ML experiment.

No external or synthetic data is used. Where the data cannot support a metric, the project **excludes it and says why**, rather than inventing it.

![KPIs](reports/figures/business/01_kpi_overview.png)

---

## Headline results

| | |
|---|---|
| Properties / transactions | 12,500 / 100,000 (2021-01-06 → 2026-08-26) |
| Total sales value (sum of `sale_price`) | $85.65B – mean $856K, median $659K |
| Clients / agents / offers | 12,500 / 12,500 / 12,500 |
| Offer acceptance | 25.2% of all offers · 48.8% of offers with an accept/reject decision |
| Cleaning | 0 rows removed, 5 flag columns added, 0 foreign-key violations |
| ML (offer acceptance) | **No reliable signal** (hold-out AUC 0.515, 95% CI 0.485–0.546; permutation p = 0.57) |

## Gallery

| | |
|---|---|
| ![Monthly trend](reports/figures/business/03_monthly_trend.png) | ![Data quality](reports/figures/eda/15_data_quality_findings.png) |
| *Sales are stable in 2022–2025; the 2021 ramp-up and 2026 drop come from the data's date structure.* | *81 automated checks: what was found and flagged.* |
| ![Sale vs property price](reports/figures/eda/07_sale_vs_property_price.png) | ![Model evaluation](reports/figures/model/01_model_evaluation.png) |
| *Sale price is unrelated to the property's recorded price (ρ ≈ 0).* | *The offer-acceptance model scores at chance level.* |

### What the data quality work discovered (and why it matters)

The data loads cleanly (no orphan keys, no duplicate rows, no impossible amounts) but several **business relationships are not trustworthy**, so the analysis was designed around them:

| Finding | Consequence |
|---|---|
| Sale price is unrelated to the property's recorded price (Spearman ρ ≈ 0) | No sale-to-price ratio or price-appreciation analysis |
| Only 17 of 3,152 accepted offers match a sale for the same client + property | No offer → sale conversion; offers analysed on their own |
| Every sale is dated 0–240 days after its property's `created_at` (offers 0–180); properties exist only for 2021–2025 | The 2021 ramp-up and 2026 drop are **structural edge effects, not market trends**; trend conclusions limited to 2022–2025 |
| Neighbourhood city matches the property's city for only 7.4% of assignments | Neighbourhood analysis excluded; city/state used |
| Only 43% of sales have an agent with an agency tenure covering the sale date | Agency-level analysis excluded; agent analysis uses `transactions.agent_id` only |
| 64% of sales (and 65% of offers) pre-date the client's `created_at` | Flagged, not deleted; no cohort/tenure analysis |
| One property has 888 recorded sales spanning the full price range | Property-level price histories not analysed |

Details: [`reports/data_quality_report.md`](reports/data_quality_report.md).

---

## What the dataset does **not** support (not calculated)

Marketing CAC, ROI, lead conversion, commission / agency revenue, price per area, bedrooms/baths/year built, geo-coordinates, days on market,
offer-to-sale conversion and time-to-close, sale-to-list price ratios, neighbourhood- and agency-level performance, client demographics / lifetime value.

---

## Features

* **Pipeline** – `run_pipeline.py` runs 9 steps, verifies raw files are unchanged (SHA-256) and database integrity (`PRAGMA foreign_key_check`, `integrity_check`).
* **Data quality** – 81 automated checks (keys, duplicates, orphans, dates, amounts, formats, chronology, concentration) plus 9 relationship-reliability tests.
* **Cleaning** – every decision logged (22 entries); suspicious rows are flagged (`flag_*`), never silently dropped; KPI sensitivity to flagged rows reported.
* **SQLite** – 16 data tables + 3 metadata tables, primary/foreign keys, CHECK constraints, 23 indexes, 4 analytical views.
* **SQL analytics** – 26 reusable, single-purpose `.sql` files (22 KPI, 4 data-quality) with a named parameter (`:min_txns`).
* **EDA** – 15 charts with statistical tests; **BI** – 15 charts built from the SQL results (so charts, Excel and text always agree).
* **Reports** – Markdown reports generated from the data (no hand-typed numbers) and a 19-sheet Excel workbook with live formulas and a reconciliation sheet.
* **ML** – leakage-controlled offer-acceptance experiment, chronological hold-out, CV, bootstrap CI, permutation test; the result is reported as null.
* **Tests** – 61 pytest tests (unit tests with hand-computed answers + integration tests reconciling outputs with the raw CSVs).

## Technologies

Python 3.10+ · pandas · NumPy · Matplotlib / Seaborn · scikit-learn · SciPy · SQLite (`sqlite3`) · SQL (window functions, CTEs) · openpyxl · joblib · pytest · Jupyter.

---

## Quick start

```bash
# 1. install (a virtual environment is recommended)
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 2. raw data: the 16 CSVs are already in data/raw/. If you start from the zip instead:
python run_pipeline.py --zip /path/to/real-estate-sales-sample-database-100k-v4-csv.zip

# 3. run everything (~2 min; most of it is the model's permutation test)
python run_pipeline.py

# 4. run the tests
pytest

# optional
python run_pipeline.py --skip-ml            # skip the ML experiment (~25 s total)
RE_AS_OF_DATE=2026-12-04 python run_pipeline.py   # pin the "as-of" date used for future-date checks
jupyter notebook notebooks/01_project_walkthrough.ipynb
```

> **Reproducibility notes.** All randomness uses `random_state=42`. The only run-date-dependent value is the *as-of date* for the "dates in the future" check
> (default: today; affects only the count of future-dated repairs – 12–13 rows – recorded in the data-quality report). Set `RE_AS_OF_DATE` to pin it.
> The Excel file calculates its formulas when opened in Excel; if you view it in a tool that does not recalculate (e.g. a file previewer), open and re-save it once to cache values.

Run a single SQL file against the database (SQLite CLI or any client):

```bash
sqlite3 data/database/real_estate.db ".read sql/kpis/01_overview_kpis.sql"
```
(`14_agent_performance.sql` uses the named parameter `:min_txns`, e.g. `.parameter set :min_txns 25`.)

---

## Project structure

```
real_estate_analytics/
├── run_pipeline.py                 # entry point – runs all 9 steps
├── requirements.txt · pytest.ini
├── data/
│   ├── raw/                        # the 16 original CSVs (read-only; checksummed on every run)
│   ├── processed/raw_files_manifest.json
│   └── database/real_estate.db     # SQLite database (rebuilt on every run)
├── realestate/                     # Python package
│   ├── config.py                   # paths, parameters, schema constants
│   ├── ingest.py                   # load raw CSVs, profiling, checksums
│   ├── quality.py                  # data-quality checks + relationship-reliability tests
│   ├── cleaning.py                 # cleaning functions + CleaningLog
│   ├── database.py                 # builds SQLite DB from schema.sql / views.sql, verifies integrity
│   ├── analytics.py                # runs the reusable SQL files
│   ├── eda.py · bi_charts.py · plotting.py
│   ├── ml.py                       # offer-acceptance experiment
│   ├── reports.py                  # Markdown reports (data-driven text)
│   ├── excel_report.py             # Excel workbook
│   └── exports.py                  # clean / enriched CSV exports
├── sql/
│   ├── schema.sql · views.sql
│   ├── kpis/                       # 22 KPI / analytics queries
│   └── data_quality/               # 4 data-quality queries
├── reports/
│   ├── data_quality_report.md · cleaning_log.md · business_insights.md · model_evaluation.md
│   ├── excel/real_estate_analytics_report.xlsx
│   └── figures/{eda,business,model}/   # 33 PNG charts
├── exports/
│   ├── clean_tables/               # 16 cleaned tables + 4 enriched flat files (CSV)
│   └── analytics/                  # every SQL result, quality tables, model results (CSV)
├── models/offer_acceptance_experiment.joblib   # experiment artefact – NOT for production use
├── notebooks/01_project_walkthrough.ipynb
└── tests/                          # 61 tests
```

## Database model

```
property_types ─┐                      payment_methods ─┐
                └< properties >─ property_neighbourhoods >─ neighbourhoods
                       │ ▲
   appraisals / inspections / repairs     transactions >─ agents >─ agent_agencies >─ agencies
                                          transactions >─ clients ─< offers >─ properties
```
Metadata tables travel with the data: `data_quality_issues`, `relationship_reliability`, `cleaning_log`.
Analytical views: `v_transactions_enriched`, `v_offers_enriched`, `v_property_activity`, `v_agent_activity`.

## Key design decisions

1. **Flag, don't delete.** Nothing is removed; each suspicious record carries a boolean flag, and a sensitivity table shows the effect on KPIs.
2. **Test relationships before using them.** A join that is referentially valid can still be meaningless; each used relationship is statistically tested and the verdict drives scope.
3. **Single source of truth.** KPIs are defined once in SQL; charts, Excel and the narrative read those results, and tests reconcile totals with the raw CSVs.
4. **Avoid unsupported claims.** `properties.price` is never called a "list price" (its meaning is undocumented); "sales value" is never called "revenue" (no commission data).
5. **Report null results honestly.** The ML section ships a planted-signal test proving the code *can* detect signal, so the null result reflects the data, not a bug.

## Machine-learning experiment (summary)

*Target:* accepted vs rejected (offers that are countered / submitted / withdrawn have no final decision and are excluded).
*Features:* offer amount and ratio to property price, property type/city, timing, and history features computed only from records **strictly before** the offer.
*Validation:* chronological 80/20 hold-out, stratified 5-fold CV on the training period for model selection, bootstrap CI, label-permutation test.
*Result:* all models score at chance (CV AUC 0.49–0.50; hold-out 0.50–0.515, CI includes 0.5; 0 of 13 features significantly associated with the outcome).
*Interpretation:* these fields carry no usable information about acceptance **in this dataset**. The saved `.joblib` is an experiment artefact (its metadata carries a warning) and must not be used for decisions.
See [`reports/model_evaluation.md`](reports/model_evaluation.md).

## Limitations

* The source is a **sample database**; several of its properties (independence of sale and property prices, unlinked offers, bounded event dates) are unlike organic market data. Findings describe this dataset only.
* Money is stored as `REAL` (SQLite has no decimal type); results are rounded for presentation.
* The data quality checks use thresholds chosen for this dataset (e.g. "unreliable" if a relationship holds for < 90% of rows, or a correlation |ρ| < 0.1); they are documented in `realestate/quality.py`.
* Unit-test fixtures in `tests/conftest.py` are tiny hand-made tables used only for testing code; they are never used for analysis.
* No dashboard / UI yet (out of scope). The SQLite database, `exports/` CSVs and views are the intended hand-off to a future dashboard.

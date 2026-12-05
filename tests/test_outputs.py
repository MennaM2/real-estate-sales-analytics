"""Integration tests on the REAL pipeline outputs. Skipped automatically if the pipeline has not been run yet."""
import json

import pandas as pd
import pytest

from realestate import config, database, ingest

pytestmark = pytest.mark.skipif(not config.DB_PATH.exists(), reason="run `python run_pipeline.py` first")


def raw(name):
    return pd.read_csv(config.RAW_DIR / f"{name}.csv")


def q(sql, params=()):
    with database.connect() as c:
        return c.execute(sql, params).fetchall()


def test_raw_files_unchanged():
    assert ingest.verify_manifest()


def test_database_integrity():
    with database.connect() as c:
        assert c.execute("PRAGMA foreign_key_check").fetchall() == []
        assert c.execute("PRAGMA integrity_check").fetchone()[0] == "ok"


@pytest.mark.parametrize("table", config.TABLE_LOAD_ORDER)
def test_row_counts_match_raw(table):
    assert q(f"SELECT COUNT(*) FROM {table}")[0][0] == len(raw(table))       # no row removed anywhere


def test_sales_totals_reconcile_with_raw_csv():
    t = raw("transactions")
    n, total = q("SELECT COUNT(*), SUM(sale_price) FROM transactions")[0]
    assert n == len(t) and total == pytest.approx(t.sale_price.sum(), rel=1e-9)
    k = pd.read_csv(config.ANALYTICS_EXPORT_DIR / "overview_kpis.csv").iloc[0]
    assert k.total_sales_value == pytest.approx(t.sale_price.sum(), abs=0.01)
    assert k.median_sale_price == pytest.approx(t.sale_price.median(), abs=0.01)
    assert k.avg_sale_price == pytest.approx(t.sale_price.mean(), abs=0.01)


def test_yearly_and_segment_tables_add_up_to_total():
    total = pd.read_csv(config.ANALYTICS_EXPORT_DIR / "overview_kpis.csv").iloc[0].total_sales_value
    for f, col in [("yearly_sales", "total_sales_value"), ("property_type_performance", "total_sales_value"), ("city_performance", "total_sales_value"),
                   ("state_performance", "total_sales_value"), ("payment_method_performance", "total_sales_value"), ("sale_price_bands", "total_sales_value")]:
        assert pd.read_csv(config.ANALYTICS_EXPORT_DIR / f"{f}.csv")[col].sum() == pytest.approx(total, abs=1.0), f


def test_offer_kpis_match_raw():
    o = raw("offers"); k = pd.read_csv(config.ANALYTICS_EXPORT_DIR / "overview_kpis.csv").iloc[0]
    assert k.accepted_offers == (o.status == "accepted").sum()
    assert k.offer_acceptance_rate_pct == pytest.approx(100 * (o.status == "accepted").mean(), abs=0.01)
    dec = o[o.status.isin(["accepted", "rejected"])]
    assert k.offer_acceptance_rate_decided_pct == pytest.approx(100 * (dec.status == "accepted").mean(), abs=0.01)


def test_flags_match_independent_pandas_calculation():
    t = raw("transactions")
    expected = int(t.duplicated(["property_id", "transaction_date"], keep=False).sum())
    assert q("SELECT SUM(flag_same_day_property_sale) FROM transactions")[0][0] == expected


def test_clean_csv_exports_exist_and_match():
    for name in config.TABLE_LOAD_ORDER:
        p = config.CLEAN_EXPORT_DIR / f"{name}.csv"
        assert p.exists() and len(pd.read_csv(p)) == len(raw(name))
    z = pd.read_csv(config.CLEAN_EXPORT_DIR / "properties.csv", dtype={"zip_code": str}).zip_code
    assert (z.str.len() == 5).all()


def test_reports_figures_and_models_exist():
    for f in ("data_quality_report.md", "cleaning_log.md", "business_insights.md"):
        assert (config.REPORTS_DIR / f).stat().st_size > 500
    assert len(list(config.EDA_FIG_DIR.glob("*.png"))) >= 14 and len(list(config.BI_FIG_DIR.glob("*.png"))) >= 14
    if (config.MODEL_DIR / "offer_acceptance_experiment.joblib").exists():
        assert (config.REPORTS_DIR / "model_evaluation.md").exists() and len(list(config.MODEL_FIG_DIR.glob("*.png"))) == 3


def test_excel_report_structure_and_reconciliation():
    from openpyxl import load_workbook
    p = config.EXCEL_DIR / "real_estate_analytics_report.xlsx"
    wb = load_workbook(p, data_only=True)
    assert {"Overview", "Yearly", "Monthly", "Offers", "DataQuality", "CleaningLog", "Notes"} <= set(wb.sheetnames)
    statuses = [r[3] for r in wb["Overview"].iter_rows(min_row=1, values_only=True) if r[3] in ("OK", "CHECK")]
    if statuses:                                   # cached values exist (file was recalculated by LibreOffice/Excel)
        assert set(statuses) == {"OK"}
    else:                                          # freshly written by openpyxl: Excel computes on open – verify the formulas exist
        ov = load_workbook(p)["Overview"]
        assert sum(1 for r in ov.iter_rows(values_only=True) if isinstance(r[3], str) and r[3].startswith("=IF(ABS(")) >= 6
    errs = [c.coordinate for ws in wb.worksheets for row in ws.iter_rows() for c in row if isinstance(c.value, str) and c.value.startswith("#")]
    assert errs == []
    assert any(isinstance(c.value, str) and c.value.startswith("=") for row in load_workbook(p)["Yearly"].iter_rows() for c in row)   # formulas are live


def test_model_verdict_is_consistent_with_metrics():
    p = config.ANALYTICS_EXPORT_DIR / "model_test_results.csv"
    if not p.exists():
        pytest.skip("model not run")
    te = pd.read_csv(p); real = te[te.model != "Baseline (class prior)"]
    text = (config.REPORTS_DIR / "model_evaluation.md").read_text()
    if "no reliable signal" in text.lower():
        assert ((real.test_auc_ci_low <= 0.5) | (real.test_roc_auc < 0.6)).all()

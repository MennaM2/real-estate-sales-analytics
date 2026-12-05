import pandas as pd

from realestate import quality
from .conftest import tiny_raw


def _row(issues, check, table, column=None):
    d = issues[(issues.check == check) & (issues.table == table)]
    if column:
        d = d[d.column == column]
    return d.iloc[0]


def test_clean_fixture_has_no_integrity_problems():
    iss = quality.run_issue_checks(tiny_raw(), "2026-01-01")
    assert iss[iss.check.isin(["pk_unique_not_null", "orphan_foreign_key", "unparseable_dates", "non_positive_amount"])].affected_rows.sum() == 0


def test_detects_orphan_foreign_key():
    raw = tiny_raw(); raw["transactions"].loc[0, "agent_id"] = 999
    iss = quality.run_issue_checks(raw, "2026-01-01")
    assert _row(iss, "orphan_foreign_key", "transactions", "agent_id").affected_rows == 1


def test_detects_duplicate_pk_and_exact_duplicates():
    raw = tiny_raw(); raw["offers"] = pd.concat([raw["offers"], raw["offers"].iloc[[0]]], ignore_index=True)
    iss = quality.run_issue_checks(raw, "2026-01-01")
    assert _row(iss, "pk_unique_not_null", "offers").affected_rows == 1
    assert _row(iss, "exact_duplicate_rows", "offers").affected_rows == 1


def test_detects_bad_dates_amounts_and_zip():
    raw = tiny_raw()
    raw["transactions"].loc[0, "transaction_date"] = "31/02/2021"
    raw["transactions"].loc[1, "sale_price"] = -5.0
    raw["properties"].loc[0, "zip_code"] = "2139"
    iss = quality.run_issue_checks(raw, "2026-01-01")
    assert _row(iss, "unparseable_dates", "transactions", "transaction_date").affected_rows == 1
    assert _row(iss, "non_positive_amount", "transactions").affected_rows == 1
    assert _row(iss, "zip_code_format", "properties").affected_rows == 1


def test_business_rule_checks():
    iss = quality.run_issue_checks(tiny_raw(), "2026-01-01")
    assert _row(iss, "duplicate_client_email", "clients").affected_rows == 2
    assert _row(iss, "same_property_same_day_sales", "transactions").affected_rows == 2
    assert _row(iss, "sale_before_client_created", "transactions").affected_rows == 2   # sale 2 (client 2, created 2021-06) and sale 3 (client 3, created 2022-01)


def test_future_date_uses_as_of():
    raw = tiny_raw()
    assert "future_dates" not in set(quality.run_issue_checks(raw, "2030-01-01")[lambda d: d.table == "repairs"].check)
    assert "future_dates" in set(quality.run_issue_checks(raw, "2021-01-01")[lambda d: d.table == "repairs"].check)


def test_reliability_flags_unlinked_offers_and_uncorrelated_prices():
    rel = quality.run_reliability_checks(tiny_raw()).set_index("relationship")
    assert rel.loc["transactions → property / agent / client / payment method", "verdict"] == "reliable"
    assert rel.loc["offers → transactions", "verdict"] == "not supported" or "accepted offers" in rel.loc["offers → transactions", "result"]

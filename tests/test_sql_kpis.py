"""Every KPI query is checked against values computed by hand on the tiny fixture:
sales 100k..600k (total 2.1M, mean 350k, median 350k), offers 2 accepted / 2 rejected / 1 countered / 1 submitted."""
import pytest

from realestate import analytics, config, database


@pytest.fixture()
def kpis(tiny_db):
    return analytics.run_all(tiny_db)


def test_every_sql_file_runs(kpis):
    k, dq = kpis
    assert len(k) == len(list(config.KPI_SQL_DIR.glob("*.sql"))) and len(dq) == len(list(config.DQ_SQL_DIR.glob("*.sql")))


def test_overview_kpis(kpis):
    o = kpis[0]["overview_kpis"].iloc[0]
    assert (o.total_transactions, o.total_properties, o.total_clients, o.total_offers) == (6, 3, 3, 6)
    assert o.total_sales_value == 2_100_000 and o.avg_sale_price == 350_000 and o.median_sale_price == 350_000   # even count -> mean of middle two
    assert o.accepted_offers == 2
    assert o.offer_acceptance_rate_pct == pytest.approx(33.33, abs=.01)
    assert o.offer_acceptance_rate_decided_pct == 50.0                       # 2 accepted / (2 accepted + 2 rejected)
    assert o.first_transaction_date == "2021-03-01" and o.last_transaction_date == "2022-12-31"


def test_median_odd_count_pattern(tiny_db):
    with database.connect(tiny_db) as c:
        c.execute("DELETE FROM transactions WHERE transaction_id = 6")
        c.commit()
    o = analytics.run_sql_file(database.connect(tiny_db), config.KPI_SQL_DIR / "01_overview_kpis.sql").iloc[0]
    assert o.median_sale_price == 300_000                                       # 100,200,300,400,500 -> 300


def test_yearly_sales(kpis):
    y = kpis[0]["yearly_sales"].set_index("sale_year")
    assert y.transactions.to_dict() == {2021: 3, 2022: 3}
    assert y.total_sales_value.to_dict() == {2021: 600_000, 2022: 1_500_000}
    assert y.median_sale_price.to_dict() == {2021: 200_000, 2022: 500_000}
    assert y.is_partial_year.tolist() == [0, 0]                                 # last transaction is 2022-12-31
    assert y.loc[2022, "yoy_sales_value_pct"] == 150.0 and y.loc[2022, "yoy_transactions_pct"] == 0.0


def test_monthly_and_like_for_like(kpis):
    m = kpis[0]["monthly_sales"]
    assert m.transactions.sum() == 6 and m.year_month.iloc[0] == "2021-03"
    lfl = kpis[0]["ytd_like_for_like"].set_index("sale_year")
    assert lfl.transactions.to_dict() == {2021: 3, 2022: 3}                      # cutoff 12-31 includes everything


def test_segment_performance(kpis):
    k = kpis[0]
    pt = k["property_type_performance"].set_index("property_type")
    assert pt.loc["condo", "transactions"] == 4 and pt.loc["condo", "total_sales_value"] == 1_200_000   # props 1 & 2: 100+200+300+600k
    assert pt.loc["duplex", "total_sales_value"] == 900_000
    assert pt.share_of_sales_value_pct.sum() == pytest.approx(100, abs=.02)
    city = k["city_performance"].set_index("city")
    assert city.loc["Boston", "total_sales_value"] == 1_200_000 and city.loc["Austin", "transactions"] == 2
    pay = k["payment_method_performance"].set_index("payment_method")
    assert pay.loc["cash", "transactions"] == 3 and pay.loc["cash", "total_sales_value"] == 800_000      # sales 1, 2, 5
    assert pay.loc["va_loan", "total_sales_value"] == 1_300_000                                         # sales 3, 4, 6


def test_offer_queries(kpis):
    k = kpis[0]
    s = k["offers_by_status"].set_index("status").offers.to_dict()
    assert s == {"accepted": 2, "rejected": 2, "countered": 1, "submitted": 1}
    y = k["offer_acceptance_by_year"].set_index("offer_year")
    assert y.loc[2021, "acceptance_rate_decided_pct"] == 50.0
    assert k["offer_acceptance_by_property_type"].offers.sum() == 6


def test_agent_queries(kpis):
    k = kpis[0]
    assert k["agent_performance"].empty                                          # min_txns = 25 hides everyone
    d = k["agent_value_deciles"]
    assert d.agents.sum() == 3 and d.total_sales_value.sum() == 2_100_000 and d.cumulative_share_pct.iloc[-1] == 100.0


def test_agent_parameter_is_honoured(tiny_db):
    with database.connect(tiny_db) as c:
        r = analytics.run_sql_file(c, config.KPI_SQL_DIR / "14_agent_performance.sql", {"min_txns": 3})
    assert r.agent_id.tolist() == [1] and r.transactions.iloc[0] == 3 and r.total_sales_value.iloc[0] == 900_000


def test_client_and_price_band_queries(kpis):
    k = kpis[0]
    f = k["client_purchase_frequency"].set_index("transactions_per_client").clients
    assert f.sum() == 3 and f.loc["2-5"] == 3                                     # clients buy 2, 2, 2 times
    b = k["sale_price_bands"]
    assert b.transactions.sum() == 6 and b.share_of_sales_value_pct.sum() == pytest.approx(100, abs=.02)
    assert set(k["client_email_domains"].email_domain) == {"x.com"}


def test_sensitivity_and_flag_summary(kpis):
    k, dq = kpis
    s = k["kpi_sensitivity_flagged_records"].set_index("scenario").transactions
    assert s["All transactions"] == 6 and s["Excluding same-property same-day sales"] == 4
    assert s["Excluding sales dated before client record creation"] == 4         # sales 2 and 3 are before their client's created_at
    f = dq["flag_summary"].set_index("flag").flagged_rows
    assert f["flag_same_day_property_sale"] == 2 and f["flag_duplicate_email"] == 2
    assert dq["orphan_checks"].orphan_rows.sum() == 0

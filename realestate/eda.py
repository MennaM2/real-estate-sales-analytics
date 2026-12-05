"""Exploratory data analysis charts. All data is read from the SQLite database."""
from __future__ import annotations

import logging
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from scipy import stats

from . import config, database
from .plotting import ACCENT, MUTED, PRIMARY, int_fmt, money_fmt, save, set_style

log = logging.getLogger(__name__)
OUT = config.EDA_FIG_DIR


def load_frames(db_path: Path = config.DB_PATH) -> dict[str, pd.DataFrame]:
    with database.connect(db_path) as conn:
        q = lambda sql: pd.read_sql_query(sql, conn)
        return {
            "txn": q("SELECT * FROM v_transactions_enriched"),
            "offers": q("SELECT * FROM v_offers_enriched"),
            "props": q("SELECT * FROM v_property_activity"),
            "agents": q("SELECT * FROM v_agent_activity"),
            "clients": q("""SELECT c.client_id, c.created_at, substr(c.email, instr(c.email,'@')+1) AS email_domain,
                                   COUNT(t.transaction_id) AS txns
                            FROM clients c LEFT JOIN transactions t USING (client_id) GROUP BY c.client_id"""),
            "appraisals": q("SELECT a.appraised_value, p.price AS property_price FROM appraisals a JOIN properties p USING (property_id)"),
            "inspections": q("SELECT result FROM inspections"),
            "repairs": q("SELECT cost FROM repairs"),
            "prop_created": q("SELECT property_id, created_at FROM properties"),
        }


# ---------------------------------------------------------------------------------
def property_overview(f):
    props, txn = f["props"], f["txn"]
    fig, axes = plt.subplots(1, 3, figsize=(17, 5.2))
    order = props.property_type.value_counts().index
    sns.countplot(data=props, y="property_type", order=order, color=PRIMARY, ax=axes[0])
    axes[0].set_xlim(0, props.property_type.value_counts().max() * 1.15)
    axes[0].set_title("Properties by type"); axes[0].set_xlabel("Properties"); axes[0].set_ylabel("")
    for c in axes[0].containers:
        axes[0].bar_label(c, fmt="{:,.0f}", padding=3, fontsize=9)
    sns.boxplot(data=props, y="property_type", x="property_price", order=order, color="#8fb8de", ax=axes[1], fliersize=2)
    axes[1].xaxis.set_major_formatter(money_fmt); axes[1].set_title("Recorded property price by type"); axes[1].set_xlabel("Property price"); axes[1].set_ylabel("")
    axes[1].set_yticklabels([])                       # same order as the left panel
    city_order = props.city.value_counts().index[:12]
    sns.countplot(data=props[props.city.isin(city_order)], y="city", order=city_order, color=ACCENT, ax=axes[2])
    axes[2].set_title("Properties by city (top 12 of %d)" % props.city.nunique()); axes[2].set_xlabel("Properties"); axes[2].set_ylabel("")
    for c in axes[2].containers:
        axes[2].bar_label(c, fmt="{:,.0f}", padding=3, fontsize=9)
    fig.subplots_adjust(wspace=0.32)
    fig.suptitle("Property portfolio – distribution and characteristics", fontsize=15, fontweight="bold", y=1.02)
    return save(fig, OUT / "01_property_overview.png")


def property_price_distribution(f):
    props = f["props"]
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.8))
    sns.histplot(props.property_price, bins=50, color=PRIMARY, ax=axes[0])
    for v, c, l in [(props.property_price.median(), ACCENT, "median"), (props.property_price.mean(), "black", "mean")]:
        axes[0].axvline(v, color=c, ls="--", label=f"{l} {money_fmt(v)}")
    axes[0].legend(); axes[0].xaxis.set_major_formatter(money_fmt); axes[0].set_title("Recorded property price"); axes[0].set_xlabel("Price"); axes[0].yaxis.set_major_formatter(int_fmt)
    sns.histplot(np.log10(props.property_price), bins=50, color="#2e86ab", ax=axes[1])
    axes[1].set_title("Same data on a log10 scale"); axes[1].set_xlabel("log10(price)")
    skew = stats.skew(props.property_price)
    fig.suptitle(f"Property prices: {money_fmt(props.property_price.min())} – {money_fmt(props.property_price.max())}, skewness {skew:.2f}", fontsize=13, fontweight="bold", y=1.02)
    return save(fig, OUT / "02_property_price_distribution.png")


def properties_created_per_year(f):
    pc = f["prop_created"].assign(year=lambda d: pd.to_datetime(d.created_at).dt.year, month=lambda d: pd.to_datetime(d.created_at).dt.to_period("M").astype(str))
    m = pc.groupby("month").size()
    fig, ax = plt.subplots(figsize=(13, 4.2))
    ax.bar(range(len(m)), m.values, color=PRIMARY)
    ax.set_xticks(range(0, len(m), 6)); ax.set_xticklabels(m.index[::6], rotation=45, ha="right")
    ax.set_title("Properties created per month (inventory entering the database)"); ax.set_ylabel("Properties")
    return save(fig, OUT / "03_properties_created_per_month.png",
                "Properties exist only for 2021-01 → 2025-12; sales and offers occur after their property's creation date.")


def sale_price_distribution(f):
    t = f["txn"]
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.8))
    sns.histplot(t.sale_price, bins=60, color=PRIMARY, ax=axes[0])
    axes[0].axvline(t.sale_price.median(), color=ACCENT, ls="--", label=f"median {money_fmt(t.sale_price.median())}")
    axes[0].axvline(t.sale_price.mean(), color="black", ls="--", label=f"mean {money_fmt(t.sale_price.mean())}")
    axes[0].legend(); axes[0].xaxis.set_major_formatter(money_fmt); axes[0].yaxis.set_major_formatter(int_fmt)
    axes[0].set_title("Sale price distribution"); axes[0].set_xlabel("Sale price")
    sns.histplot(np.log10(t.sale_price), bins=60, color="#2e86ab", ax=axes[1])
    axes[1].set_title("Log10 scale"); axes[1].set_xlabel("log10(sale price)")
    fig.suptitle("Sale prices are right-skewed: the mean sits above the median", fontsize=13, fontweight="bold", y=1.02)
    return save(fig, OUT / "04_sale_price_distribution.png")


def sale_price_by_segment(f):
    t = f["txn"]
    fig, axes = plt.subplots(1, 2, figsize=(15, 5))
    o1 = t.groupby("property_type").sale_price.median().sort_values().index
    sns.boxplot(data=t, y="property_type", x="sale_price", order=o1, color="#8fb8de", ax=axes[0], fliersize=1)
    axes[0].xaxis.set_major_formatter(money_fmt); axes[0].set_title("Sale price by property type"); axes[0].set_ylabel(""); axes[0].set_xlabel("Sale price")
    o2 = t.groupby("payment_method").sale_price.median().sort_values().index
    sns.boxplot(data=t, y="payment_method", x="sale_price", order=o2, color="#f3c19e", ax=axes[1], fliersize=1)
    axes[1].xaxis.set_major_formatter(money_fmt); axes[1].set_title("Sale price by payment method"); axes[1].set_ylabel(""); axes[1].set_xlabel("Sale price")
    # Kruskal-Wallis: is any segment different?
    kw_t = stats.kruskal(*[g.sale_price.values for _, g in t.groupby("property_type")])
    kw_p = stats.kruskal(*[g.sale_price.values for _, g in t.groupby("payment_method")])
    return save(fig, OUT / "05_sale_price_by_segment.png",
                f"Kruskal-Wallis test: property type p = {kw_t.pvalue:.3f}; payment method p = {kw_p.pvalue:.3f} (p > 0.05 → no evidence the price distributions differ).")


def sales_per_property(f):
    props = f["props"]
    c = props.txn_count
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.8))
    sns.histplot(c, bins=np.unique(np.r_[0:41, c.max()]), color=PRIMARY, ax=axes[0])
    axes[0].set_xlim(0, 40); axes[0].set_title("Recorded sales per property (axis cut at 40)"); axes[0].set_xlabel("Sales per property"); axes[0].set_ylabel("Properties")
    s = np.sort(c.values)[::-1]
    axes[1].loglog(np.arange(1, len(s) + 1), np.maximum(s, 1), color=ACCENT)
    axes[1].set_title("Rank vs. sales count (log-log)"); axes[1].set_xlabel("Property rank"); axes[1].set_ylabel("Sales")
    fig.suptitle(f"Heavy-tailed: median {c.median():.0f} sales per property, maximum {c.max()} (property_id {props.loc[c.idxmax(), 'property_id']})", fontsize=13, fontweight="bold", y=1.02)
    return save(fig, OUT / "06_sales_per_property.png",
                "The same property appears in many sales; property-level conclusions should be read with this in mind.")


def sale_vs_property_price(f):
    t = f["txn"]
    rho = stats.spearmanr(t.sale_price, t.property_price)[0]
    fig, ax = plt.subplots(figsize=(7.5, 6.5))
    hb = ax.hexbin(t.property_price, t.sale_price, gridsize=45, cmap="Blues", mincnt=1, bins="log")
    ax.plot([8.5e4, 2.4e6], [8.5e4, 2.4e6], color=ACCENT, ls="--", label="sale price = property price")
    ax.xaxis.set_major_formatter(money_fmt); ax.yaxis.set_major_formatter(money_fmt)
    ax.set_xlabel("Property price (properties.price)"); ax.set_ylabel("Sale price (transactions.sale_price)")
    ax.set_title(f"Sale price vs property price – Spearman ρ = {rho:.3f}"); ax.legend(loc="upper right")
    fig.colorbar(hb, label="transactions (log)")
    return save(fig, OUT / "07_sale_vs_property_price.png",
                "No relationship: sale price is not anchored to the property's recorded price, so sale-to-price ratios are not meaningful.")


def timing_structure(f):
    t, o = f["txn"], f["offers"]
    lag_t = (pd.to_datetime(t.transaction_date) - pd.to_datetime(t.property_created_at).dt.normalize()).dt.days
    p = f["props"].set_index("property_id").created_at
    lag_o = (pd.to_datetime(o.offer_date) - pd.to_datetime(o.property_id.map(p)).dt.normalize()).dt.days
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.5))
    sns.histplot(lag_t, bins=48, color=PRIMARY, ax=axes[0]); axes[0].set_title(f"Days from property creation to SALE ({lag_t.min()}–{lag_t.max()})")
    sns.histplot(lag_o, bins=36, color=ACCENT, ax=axes[1]); axes[1].set_title(f"Days from property creation to OFFER ({lag_o.min()}–{lag_o.max()})")
    for a in axes: a.set_xlabel("Days after property created_at"); a.set_ylabel("Records")
    return save(fig, OUT / "08_event_timing_structure.png",
                "Event dates are bounded and evenly spread after property creation → time trends mostly mirror when properties were created (edge effects in 2021 and 2026).")


def client_overview(f):
    c = f["clients"]
    fig, axes = plt.subplots(1, 3, figsize=(17, 4.8))
    m = pd.to_datetime(c.created_at).dt.to_period("M").astype(str).value_counts().sort_index()
    axes[0].bar(range(len(m)), m.values, color=PRIMARY); axes[0].set_xticks(range(0, len(m), 4)); axes[0].set_xticklabels(m.index[::4], rotation=45, ha="right")
    axes[0].set_title("Client records created per month"); axes[0].set_ylabel("Clients")
    bins = pd.cut(c.txns, [-1, 0, 1, 5, 10, 20, 10_000], labels=["0", "1", "2-5", "6-10", "11-20", "21+"])
    b = bins.value_counts().reindex(["0", "1", "2-5", "6-10", "11-20", "21+"])
    axes[1].bar(b.index, b.values, color=ACCENT); axes[1].set_title("Clients by number of purchases"); axes[1].set_xlabel("Transactions per client")
    for i, v in enumerate(b.values): axes[1].text(i, v, f"{v:,}", ha="center", va="bottom", fontsize=9)
    d = c.email_domain.value_counts()
    axes[2].barh(d.index[::-1], d.values[::-1], color="#2e86ab"); axes[2].set_title("Client e-mail providers")
    for i, v in enumerate(d.values[::-1]): axes[2].text(v, i, f" {v:,}", va="center", fontsize=9)
    axes[2].set_xlim(0, d.max() * 1.2); fig.subplots_adjust(wspace=0.38)
    fig.suptitle("Client characteristics (the data holds name, e-mail, phone and record-creation time only)", fontsize=14, fontweight="bold", y=1.03)
    return save(fig, OUT / "09_client_overview.png")


def offers_overview(f):
    o = f["offers"]
    fig, axes = plt.subplots(1, 3, figsize=(17, 4.8))
    order = o.status.value_counts().index
    sns.countplot(data=o, x="status", order=order, color=PRIMARY, ax=axes[0]); axes[0].set_title("Offers by status"); axes[0].set_xlabel("")
    for c in axes[0].containers: axes[0].bar_label(c, fmt="{:,.0f}", padding=2, fontsize=9)
    sns.boxplot(data=o, x="status", y="offer_amount", order=order, color="#8fb8de", ax=axes[1], fliersize=1)
    axes[1].yaxis.set_major_formatter(money_fmt); axes[1].set_title("Offer amount by status"); axes[1].set_xlabel("")
    sns.boxplot(data=o, x="status", y="offer_to_property_price_ratio", order=order, color="#f3c19e", ax=axes[2], fliersize=1)
    axes[2].set_yscale("log"); axes[2].axhline(1, color="black", ls=":"); axes[2].set_title("Offer ÷ property price (log scale)"); axes[2].set_xlabel("")
    kw = stats.kruskal(*[g.offer_amount.values for _, g in o.groupby("status")])
    return save(fig, OUT / "10_offers_overview.png",
                f"Kruskal-Wallis on offer amount across statuses: p = {kw.pvalue:.3f}. The ratio spreads far beyond 1 because offers are not anchored to property price.")


def agent_overview(f):
    a = f["agents"]; a = a[a.txn_count > 0].sort_values("total_sales_value", ascending=False)
    fig, axes = plt.subplots(1, 2, figsize=(14, 4.8))
    sns.histplot(a.txn_count, bins=np.unique(np.r_[0:51, a.txn_count.max()]), color=PRIMARY, ax=axes[0]); axes[0].set_xlim(0, 50)
    axes[0].set_title("Transactions per agent (axis cut at 50)"); axes[0].set_xlabel("Transactions"); axes[0].set_ylabel("Agents")
    cum = a.total_sales_value.cumsum() / a.total_sales_value.sum(); x = np.arange(1, len(a) + 1) / len(a)
    axes[1].plot(x * 100, cum * 100, color=ACCENT, lw=2); axes[1].plot([0, 100], [0, 100], color=MUTED, ls="--", label="equal share")
    axes[1].set_xlabel("% of agents (highest sales value first)"); axes[1].set_ylabel("Cumulative % of sales value")
    i = int(len(a) * .1); axes[1].annotate(f"top 10% of agents → {cum.iloc[i]*100:.0f}% of value", (10, cum.iloc[i] * 100), (28, 38), arrowprops=dict(arrowstyle="->"))
    axes[1].set_title("Concentration of sales value across agents"); axes[1].legend(loc="lower right")
    return save(fig, OUT / "11_agent_overview.png", "Agent attribution uses transactions.agent_id only (valid for all sales). Agency attribution is excluded (unreliable).")


def correlation_heatmap(f):
    t = f["txn"].copy()
    t["days_since_property_created"] = (pd.to_datetime(t.transaction_date) - pd.to_datetime(t.property_created_at).dt.normalize()).dt.days
    t["property_sales_count"] = t.property_id.map(t.groupby("property_id").size())
    t["agent_sales_count"] = t.agent_id.map(t.groupby("agent_id").size())
    t["client_purchase_count"] = t.client_id.map(t.groupby("client_id").size())
    cols = ["sale_price", "property_price", "days_since_property_created", "property_sales_count", "agent_sales_count", "client_purchase_count", "sale_month", "sale_year"]
    corr = t[cols].corr(method="spearman")
    fig, ax = plt.subplots(figsize=(9, 7.2))
    sns.heatmap(corr, annot=True, fmt=".2f", cmap="RdBu_r", vmin=-1, vmax=1, center=0, square=True, cbar_kws={"label": "Spearman ρ"}, ax=ax)
    ax.set_title("Rank correlations between numeric variables (transaction level)")
    max_abs = corr["sale_price"].drop("sale_price").abs().max()
    return save(fig, OUT / "12_correlation_heatmap.png",
                f"sale_price: largest |ρ| with any other variable = {max_abs:.3f}. The only non-trivial values involve calendar fields (sale_month, sale_year).")


def outlier_analysis(f):
    t, o, p, a, r = f["txn"], f["offers"], f["props"], f["appraisals"], f["repairs"]
    series = {"Sale price": t.sale_price, "Property price": p.property_price, "Offer amount": o.offer_amount,
              "Appraised value": a.appraised_value, "Repair cost": r.cost}
    fig, axes = plt.subplots(1, 5, figsize=(18, 4.6))
    rows = []
    for ax, (name, s) in zip(axes, series.items()):
        q1, q3 = s.quantile([.25, .75]); lo, hi = q1 - 1.5 * (q3 - q1), q3 + 1.5 * (q3 - q1)
        n_out = int(((s < lo) | (s > hi)).sum())
        sns.boxplot(y=s, ax=ax, color="#8fb8de", fliersize=2); ax.yaxis.set_major_formatter(money_fmt)
        ax.set_title(f"{name}\nIQR outliers: {n_out}"); ax.set_ylabel("")
        rows.append((name, n_out))
    fig.suptitle("Outlier screen (1.5 × IQR rule): amounts are bounded; no statistical outliers in any monetary column", fontsize=13, fontweight="bold", y=1.04)
    return save(fig, OUT / "13_outlier_screen.png")


def supporting_tables(f):
    fig, axes = plt.subplots(1, 3, figsize=(16, 4.6))
    i = f["inspections"].result.value_counts()
    axes[0].bar(i.index, i.values, color=[PRIMARY, "#2e86ab", ACCENT][: len(i)]); axes[0].set_title("Inspection results")
    for k, v in enumerate(i.values): axes[0].text(k, v, f"{v:,} ({v/i.sum():.0%})", ha="center", va="bottom", fontsize=9)
    sns.histplot(f["repairs"].cost, bins=40, color=PRIMARY, ax=axes[1]); axes[1].xaxis.set_major_formatter(money_fmt); axes[1].set_title("Repair cost distribution"); axes[1].set_xlabel("Cost")
    a = f["appraisals"]; rho = stats.spearmanr(a.appraised_value, a.property_price)[0]
    axes[2].hexbin(a.property_price, a.appraised_value, gridsize=35, cmap="Blues", mincnt=1, bins="log")
    axes[2].xaxis.set_major_formatter(money_fmt); axes[2].yaxis.set_major_formatter(money_fmt)
    axes[2].set_xlabel("Property price"); axes[2].set_ylabel("Appraised value"); axes[2].set_title(f"Appraised value vs property price (ρ = {rho:.3f})")
    return save(fig, OUT / "14_supporting_tables.png", "Inspections, repairs and appraisals are loaded and profiled; they are not used for business KPIs.")


def data_quality_flags(issues: pd.DataFrame):
    d = issues[(issues.affected_rows > 0) & (~issues.severity.isin(["info"])) & (issues.check != "missing_values")].copy()
    d["label"] = d.table + " · " + d.check.str.replace("_", " ")
    d = d.sort_values("pct_affected")
    colors = d.severity.map({"high": "#c1121f", "medium": ACCENT, "low": "#f2a900"}).fillna(MUTED)
    fig, ax = plt.subplots(figsize=(11, max(3, .6 * len(d) + 1.5)))
    ax.barh(d.label, d.pct_affected, color=colors)
    for y, (pct, n) in enumerate(zip(d.pct_affected, d.affected_rows)): ax.text(pct, y, f"  {pct:.1f}%  ({n:,} rows)", va="center", fontsize=9)
    ax.set_xlim(0, max(d.pct_affected.max() * 1.35, 5)); ax.set_xlabel("% of table rows affected"); ax.set_title("Data-quality findings (non-zero checks; red = high, orange = medium, yellow = low)")
    return save(fig, OUT / "15_data_quality_findings.png")


def run_all(issues: pd.DataFrame, db_path: Path = config.DB_PATH) -> list[Path]:
    set_style()
    f = load_frames(db_path)
    paths = []
    for fn in (property_overview, property_price_distribution, properties_created_per_year, sale_price_distribution,
               sale_price_by_segment, sales_per_property, sale_vs_property_price, timing_structure, client_overview,
               offers_overview, agent_overview, correlation_heatmap, outlier_analysis, supporting_tables):
        paths.append(fn(f)); log.info("EDA chart: %s", paths[-1].name)
    paths.append(data_quality_flags(issues))
    return paths

"""Business-intelligence charts. Built from the results of the SQL KPI files, so every chart
is guaranteed to agree with the KPI tables, Excel report and written insights."""
from __future__ import annotations

import logging

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from . import config
from .plotting import ACCENT, MUTED, PALETTE, PRIMARY, int_fmt, money, money_fmt, save, set_style, wilson_ci

log = logging.getLogger(__name__)
OUT = config.BI_FIG_DIR


def kpi_overview(k):
    o = k["overview_kpis"].iloc[0]
    tiles = [
        ("Properties", f"{o.total_properties:,.0f}"), ("Transactions", f"{o.total_transactions:,.0f}"),
        ("Total sales value", money(o.total_sales_value)), ("Average sale price", money(o.avg_sale_price)),
        ("Median sale price", money(o.median_sale_price)), ("Clients", f"{o.total_clients:,.0f}"),
        ("Agents", f"{o.total_agents:,.0f}"), ("Offers", f"{o.total_offers:,.0f}"),
        ("Acceptance rate\n(all offers)", f"{o.offer_acceptance_rate_pct:.1f}%"),
        ("Acceptance rate\n(accepted vs rejected only)", f"{o.offer_acceptance_rate_decided_pct:.1f}%"),
    ]
    fig, axes = plt.subplots(2, 5, figsize=(16, 5.2))
    for ax, (label, val) in zip(axes.ravel(), tiles):
        ax.axis("off"); ax.add_patch(plt.Rectangle((0.02, 0.05), 0.96, 0.9, fill=True, color="#eef3f8", ec="#c9d6e3", transform=ax.transAxes))
        ax.text(0.5, 0.57, val, ha="center", va="center", fontsize=24, fontweight="bold", color=PRIMARY, transform=ax.transAxes)
        ax.text(0.5, 0.2, label, ha="center", va="center", fontsize=10.5, color="#333", transform=ax.transAxes)
    fig.suptitle(f"Headline KPIs · transactions {o.first_transaction_date} → {o.last_transaction_date}", fontsize=15, fontweight="bold")
    return save(fig, OUT / "01_kpi_overview.png", "Sales value = sum of sale_price (no commission data available, so agency revenue is not computed).")


def yearly_sales(k):
    y = k["yearly_sales"]
    fig, ax = plt.subplots(figsize=(11, 5.2))
    colors = [MUTED if p else PRIMARY for p in y.is_partial_year]
    bars = ax.bar(y.sale_year.astype(str), y.total_sales_value, color=colors)
    for b, p in zip(bars, y.is_partial_year):
        if p: b.set_hatch("//"); b.set_edgecolor("white")
    ax.yaxis.set_major_formatter(money_fmt); ax.set_ylabel("Total sales value")
    for i, r in y.iterrows():
        yoy = f"\n{r.yoy_sales_value_pct:+.1f}% YoY" if pd.notna(r.yoy_sales_value_pct) else ""
        ax.text(i, r.total_sales_value, f"{money(r.total_sales_value)}\n{int(r.transactions):,} txns{yoy}", ha="center", va="bottom", fontsize=9.5)
    ax.set_ylim(0, y.total_sales_value.max() * 1.3)
    ax.set_title("Sales value and transactions by year")
    last_date = k["overview_kpis"].iloc[0].last_transaction_date
    return save(fig, OUT / "02_yearly_sales.png",
                f"Hatched bar = partial year (data ends {last_date}). 2021 is also an edge year: sales only start once properties exist (see data quality report).")


def monthly_trend(k):
    m = k["monthly_sales"].copy(); m["dt"] = pd.to_datetime(m.year_month + "-01")
    fig, axes = plt.subplots(2, 1, figsize=(13, 7.5), sharex=True)
    for ax, col, col3, title, fmt in [(axes[0], "transactions", "transactions_3m_avg", "Transactions per month", int_fmt),
                                      (axes[1], "total_sales_value", "sales_value_3m_avg", "Sales value per month", money_fmt)]:
        ax.bar(m.dt, m[col], width=24, color=np.where(m.is_partial_month == 1, MUTED, "#8fb8de"))
        ax.plot(m.dt, m[col3], color=PRIMARY, lw=2.2, label="3-month average"); ax.set_title(title); ax.yaxis.set_major_formatter(fmt); ax.legend(loc="upper right")
        for a, b in [("2021-01-01", "2021-09-01"), ("2026-02-01", "2026-09-01")]:
            ax.axvspan(pd.Timestamp(a), pd.Timestamp(b), color="#f4d9c6", alpha=.35, lw=0)
    return save(fig, OUT / "03_monthly_trend.png",
                "Shaded = ramp-up (2021) and tail-off (2026), which follow from the dataset's date structure: every sale happens 0–240 days after its property's created_at.")


def like_for_like(k):
    d = k["ytd_like_for_like"]
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.6))
    w = d.calendar_window.iloc[0]
    for ax, col, fmt, title in [(axes[0], "transactions", int_fmt, "Transactions"), (axes[1], "total_sales_value", money_fmt, "Sales value")]:
        ax.bar(d.sale_year.astype(str), d[col], color=[PRIMARY] * (len(d) - 1) + [ACCENT]); ax.yaxis.set_major_formatter(fmt); ax.set_title(f"{title}, same window each year ({w})")
        for i, v in enumerate(d[col]): ax.text(i, v, fmt(v), ha="center", va="bottom", fontsize=9)
    return save(fig, OUT / "04_like_for_like_comparison.png", "Like-for-like windows remove the partial-year effect, but 2021 and 2026 remain affected by the creation-date structure (see data quality report).")


def location_performance(k):
    c = k["city_performance"].head(15).sort_values("total_sales_value")
    s = k["state_performance"].head(15).sort_values("total_sales_value")
    fig, axes = plt.subplots(1, 2, figsize=(15, 6))
    for ax, d, lab, title in [(axes[0], c, c.city, "Top 15 cities by sales value"), (axes[1], s, s.state, "Top 15 states by sales value")]:
        ax.barh(lab, d.total_sales_value, color=PRIMARY); ax.xaxis.set_major_formatter(money_fmt); ax.set_title(title)
        for i, (v, n) in enumerate(zip(d.total_sales_value, d.transactions)): ax.text(v, i, f"  {money(v)} · {n:,} txns", va="center", fontsize=8.5)
        ax.set_xlim(0, d.total_sales_value.max() * 1.35)
    return save(fig, OUT / "05_sales_by_location.png", "Location = location of the property sold (properties.city / state). Neighbourhood data is excluded (unreliable).")


def city_avg_price(k):
    c = k["city_performance"].sort_values("median_sale_price")
    fig, ax = plt.subplots(figsize=(10, 7))
    ax.hlines(c.city, c.median_sale_price, c.avg_sale_price, color=MUTED); ax.scatter(c.median_sale_price, c.city, color=ACCENT, label="median", zorder=3); ax.scatter(c.avg_sale_price, c.city, color=PRIMARY, label="mean", zorder=3)
    ax.xaxis.set_major_formatter(money_fmt); ax.legend(); ax.set_title("Mean and median sale price by city")
    spread = c.avg_sale_price.max() / c.avg_sale_price.min() - 1
    return save(fig, OUT / "06_city_price_levels.png", f"City mean prices differ by only {spread:.0%} between the highest and lowest city (all 22 cities shown).")


def property_type_performance(k):
    d = k["property_type_performance"]
    fig, axes = plt.subplots(1, 3, figsize=(17, 4.8))
    axes[0].barh(d.property_type[::-1], d.share_of_sales_value_pct[::-1], color=PRIMARY); axes[0].set_title("Share of total sales value (%)")
    for i, v in enumerate(d.share_of_sales_value_pct[::-1]): axes[0].text(v, i, f" {v:.1f}%", va="center", fontsize=9)
    axes[0].set_xlim(0, d.share_of_sales_value_pct.max() * 1.2)
    x = np.arange(len(d)); axes[1].bar(x - .2, d.avg_sale_price, .4, label="mean", color=PRIMARY); axes[1].bar(x + .2, d.median_sale_price, .4, label="median", color=ACCENT)
    axes[1].set_xticks(x); axes[1].set_xticklabels(d.property_type, rotation=40, ha="right"); axes[1].yaxis.set_major_formatter(money_fmt); axes[1].legend(); axes[1].set_title("Sale price by property type")
    axes[2].bar(d.property_type, d.transactions, color="#2e86ab"); axes[2].set_xticks(range(len(d))); axes[2].set_xticklabels(d.property_type, rotation=40, ha="right"); axes[2].set_title("Transactions"); axes[2].yaxis.set_major_formatter(int_fmt)
    return save(fig, OUT / "07_property_type_performance.png", "Differences in sales value are driven by the number of properties of each type, not by price level.")


def payment_methods(k):
    d = k["payment_method_performance"]
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.8))
    axes[0].pie(d.transactions, labels=d.payment_method, autopct="%1.1f%%", colors=PALETTE, startangle=90, counterclock=False, wedgeprops=dict(width=.45, edgecolor="white")); axes[0].set_title("Share of transactions")
    x = np.arange(len(d)); axes[1].bar(x - .2, d.avg_sale_price, .4, label="mean", color=PRIMARY); axes[1].bar(x + .2, d.median_sale_price, .4, label="median", color=ACCENT)
    axes[1].set_xticks(x); axes[1].set_xticklabels(d.payment_method, rotation=30, ha="right"); axes[1].yaxis.set_major_formatter(money_fmt); axes[1].legend(); axes[1].set_title("Sale price by payment method")
    return save(fig, OUT / "08_payment_methods.png")


def city_year_heatmap(k):
    m = k["city_year_sales_matrix"].pivot(index="city", columns="sale_year", values="total_sales_value")
    m = m.loc[m.sum(axis=1).sort_values(ascending=False).index]
    fig, ax = plt.subplots(figsize=(9, 8))
    sns.heatmap(m / 1e6, annot=True, fmt=".0f", cmap="Blues", cbar_kws={"label": "Sales value ($M)"}, ax=ax, linewidths=.5)
    ax.set_title("Sales value by city and year ($M)"); ax.set_xlabel("Sale year"); ax.set_ylabel("")
    return save(fig, OUT / "09_city_year_heatmap.png", "2021 and 2026 are edge years (see data quality report); compare cities within a column or across 2022–2025.")


def price_bands(k):
    d = k["sale_price_bands"]
    fig, ax = plt.subplots(figsize=(11, 4.8))
    x = np.arange(len(d)); ax.bar(x - .2, d.share_of_transactions_pct, .4, label="% of transactions", color=PRIMARY); ax.bar(x + .2, d.share_of_sales_value_pct, .4, label="% of sales value", color=ACCENT)
    ax.set_xticks(x); ax.set_xticklabels(d.price_band.str[3:], rotation=0); ax.set_ylabel("%"); ax.legend(); ax.set_title("Sale price bands: share of transactions vs share of value")
    return save(fig, OUT / "10_sale_price_bands.png")


def offers_funnel(k):
    s = k["offers_by_status"].sort_values("offers", ascending=True)
    fig, ax = plt.subplots(figsize=(9, 4.6))
    ax.barh(s.status, s.offers, color=[ACCENT if x == "accepted" else PRIMARY for x in s.status])
    for i, (n, p) in enumerate(zip(s.offers, s.share_of_offers_pct)): ax.text(n, i, f"  {n:,} ({p:.1f}%)", va="center")
    ax.set_xlim(0, s.offers.max() * 1.25); ax.set_title("Offers by status"); ax.xaxis.set_major_formatter(int_fmt)
    return save(fig, OUT / "11_offers_by_status.png", "Offers cannot be linked to transactions (see data quality report), so no offer→sale conversion is shown.")


def acceptance_segments(k):
    by_type, by_year = k["offer_acceptance_by_property_type"], k["offer_acceptance_by_year"]
    ov = k["overview_kpis"].iloc[0].offer_acceptance_rate_decided_pct
    fig, axes = plt.subplots(1, 2, figsize=(15, 5))
    n_seg = n_diff = 0
    for ax, d, lab, title in [(axes[0], by_type.sort_values("acceptance_rate_decided_pct"), "property_type", "by property type"),
                              (axes[1], by_year, "offer_year", "by offer year")]:
        n = d.accepted + d.rejected; lo, hi = wilson_ci(d.accepted, n); r = d.acceptance_rate_decided_pct
        n_seg += len(d); n_diff += int(((ov < lo * 100) | (ov > hi * 100)).sum())
        ax.errorbar(r, d[lab].astype(str), xerr=[r - lo * 100, hi * 100 - r], fmt="o", color=PRIMARY, capsize=4)
        ax.axvline(ov, color=ACCENT, ls="--", label=f"overall {ov:.1f}%"); ax.axvline(50, color=MUTED, ls=":", label="50%")
        ax.set_xlabel("Acceptance rate, % of decided offers (accepted ÷ (accepted + rejected))")
        ax.set_title(f"Offer acceptance {title} (95% Wilson CI)"); ax.legend(loc="upper left", framealpha=.9)
    return save(fig, OUT / "12_offer_acceptance_segments.png",
                f"{n_diff} of {n_seg} segment intervals exclude the overall rate (the overall figure is a pooled estimate; "
                "2026 is a partial year with few offers).")


def offers_monthly(k):
    m = k["offers_monthly"].copy(); m["dt"] = pd.to_datetime(m.year_month + "-01")
    fig, ax = plt.subplots(figsize=(13, 4.2)); ax.bar(m.dt, m.offers, width=24, color="#8fb8de", label="offers"); ax.bar(m.dt, m.accepted, width=24, color=PRIMARY, label="accepted")
    ax.legend(); ax.set_title("Offers per month"); ax.yaxis.set_major_formatter(int_fmt)
    return save(fig, OUT / "13_offers_monthly.png", "Offer dates also follow the creation-date structure (0–180 days after property creation).")


def agent_performance(k):
    a = k["agent_performance"].head(15).sort_values("total_sales_value"); d = k["agent_value_deciles"]
    fig, axes = plt.subplots(1, 2, figsize=(15, 5.6))
    axes[0].barh(a.agent_name + " (#" + a.agent_id.astype(str) + ")", a.total_sales_value, color=PRIMARY)
    for i, (v, n) in enumerate(zip(a.total_sales_value, a.transactions)): axes[0].text(v, i, f"  {money(v)} · {n:,} txns", va="center", fontsize=8.5)
    axes[0].set_xlim(0, a.total_sales_value.max() * 1.4); axes[0].xaxis.set_major_formatter(money_fmt); axes[0].set_title(f"Top 15 agents by sales value (min {config.MIN_AGENT_TXNS} transactions)")
    axes[1].bar(d.decile.astype(str), d.share_of_sales_value_pct, color=ACCENT); axes[1].set_xlabel("Agent decile (1 = highest sales value)"); axes[1].set_ylabel("% of total sales value"); axes[1].set_title("Sales value share by agent decile")
    ax2 = axes[1].twinx(); ax2.plot(d.decile.astype(str), d.cumulative_share_pct, color=PRIMARY, marker="o"); ax2.set_ylim(0, 105); ax2.grid(False); ax2.set_ylabel("Cumulative %", color=PRIMARY)
    return save(fig, OUT / "14_agent_performance.png", "Agent attribution uses transactions.agent_id only. Agency-level performance is not shown: agent–agency tenures are unreliable.")


def client_frequency(k):
    d = k["client_purchase_frequency"]
    fig, ax = plt.subplots(figsize=(9, 4.4)); ax.bar(d.transactions_per_client, d.clients, color=PRIMARY)
    for i, (n, p) in enumerate(zip(d.clients, d.share_of_clients_pct)): ax.text(i, n, f"{n:,}\n({p:.1f}%)", ha="center", va="bottom", fontsize=9)
    ax.set_xlabel("Transactions per client"); ax.set_ylabel("Clients"); ax.set_ylim(0, d.clients.max() * 1.2); ax.set_title("Purchases per client")
    return save(fig, OUT / "15_client_purchase_frequency.png")


def run_all(k: dict[str, pd.DataFrame]) -> list:
    set_style(); out = []
    for fn in (kpi_overview, yearly_sales, monthly_trend, like_for_like, location_performance, city_avg_price, property_type_performance,
               payment_methods, city_year_heatmap, price_bands, offers_funnel, acceptance_segments, offers_monthly, agent_performance, client_frequency):
        out.append(fn(k)); log.info("BI chart: %s", out[-1].name)
    return out

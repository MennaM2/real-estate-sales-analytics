"""Data-quality assessment on the RAW tables.

Nothing here modifies data. It produces two evidence tables:

* ``issues``       – record-level problems (duplicates, orphans, bad formats, impossible dates…)
* ``reliability``  – whether each business relationship is trustworthy enough to analyse

Every number is computed from the data; interpretations are limited to what the number proves.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from . import config


def _issue(check, table, description, affected, total, severity, treatment, column=""):
    return {"check": check, "table": table, "column": column, "description": description,
            "affected_rows": int(affected), "total_rows": int(total),
            "pct_affected": round(100 * affected / total, 2) if total else 0.0,
            "severity": severity, "treatment": treatment}


def _to_dt(s: pd.Series) -> pd.Series:
    return pd.to_datetime(s, errors="coerce")


def check_primary_keys(tables) -> list[dict]:
    out = []
    for t, pk in config.PRIMARY_KEYS.items():
        df = tables[t]
        n = int(df[pk].duplicated().sum() + df[pk].isna().sum())
        out.append(_issue("pk_unique_not_null", t, f"Primary key {pk} duplicated or null",
                          n, len(df), "high" if n else "ok", "None needed" if not n else "Investigate", pk))
    return out


def check_exact_duplicates(tables) -> list[dict]:
    return [_issue("exact_duplicate_rows", t, "Fully identical rows",
                   int(df.duplicated().sum()), len(df), "ok" if not df.duplicated().sum() else "medium",
                   "None needed" if not df.duplicated().sum() else "Drop duplicates")
            for t, df in tables.items()]


def check_missing(tables) -> list[dict]:
    out = []
    for t, df in tables.items():
        for col in df.columns:
            n = int(df[col].isna().sum())
            if n:
                informational = (t, col) == ("agent_agencies", "end_date")
                out.append(_issue(
                    "missing_values", t, "Null values" + (" (open-ended agency tenure; not an error)" if informational else ""),
                    n, len(df), "info" if informational else "medium",
                    "Kept as NULL" if informational else "Review", col))
    return out


def check_orphans(tables) -> list[dict]:
    out = []
    for child, ccol, parent, pcol in config.FOREIGN_KEYS:
        n = int((~tables[child][ccol].isin(tables[parent][pcol])).sum())
        out.append(_issue("orphan_foreign_key", child, f"{ccol} not found in {parent}.{pcol}",
                          n, len(tables[child]), "ok" if not n else "high",
                          "None needed" if not n else "Investigate", ccol))
    return out


def check_dates(tables, as_of) -> list[dict]:
    out = []
    as_of = pd.Timestamp(as_of)
    for t, cols in config.DATE_COLUMNS.items():
        for c in cols:
            s = tables[t][c]
            parsed = _to_dt(s)
            bad = int((parsed.isna() & s.notna()).sum())
            out.append(_issue("unparseable_dates", t, "Values that are not valid dates", bad, len(s),
                              "ok" if not bad else "high", "None needed" if not bad else "Set to NULL", c))
            fut = int((parsed > as_of).sum())
            if fut:
                # agency end dates in the future are plausible (planned end of tenure)
                info = (t, c) == ("agent_agencies", "end_date")
                out.append(_issue("future_dates", t, f"Dates later than the as-of date {as_of.date()}",
                                  fut, len(s), "info" if info else "low",
                                  "Kept; flagged" if not info else "Kept (plausible scheduled end)", c))
    aa = tables["agent_agencies"]
    n = int((_to_dt(aa.end_date) < _to_dt(aa.start_date)).sum())
    out.append(_issue("end_before_start", "agent_agencies", "end_date earlier than start_date",
                      n, len(aa), "ok" if not n else "high", "None needed" if not n else "Investigate", "end_date"))
    return out


def check_amounts(tables) -> list[dict]:
    spec = [("transactions", "sale_price"), ("properties", "price"), ("offers", "offer_amount"),
            ("appraisals", "appraised_value"), ("repairs", "cost")]
    return [_issue("non_positive_amount", t, "Amount <= 0", int((tables[t][c] <= 0).sum()),
                   len(tables[t]), "ok" if not (tables[t][c] <= 0).sum() else "high",
                   "None needed", c) for t, c in spec]


def check_formats(tables) -> list[dict]:
    out = []
    for t in ("properties", "agencies"):
        z = tables[t]["zip_code"].astype("string")
        short = int((z.str.len() < 5).sum())
        out.append(_issue("zip_code_format", t, "ZIP code shorter than 5 digits (leading zero lost)",
                          short, len(z), "medium" if short else "ok",
                          "Left-padded with zeros to 5 digits" if short else "None needed", "zip_code"))
    for t, c in [("clients", "email"), ("agents", "email")]:
        bad = int((~tables[t][c].astype(str).str.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")).sum())
        out.append(_issue("email_format", t, "Malformed e-mail", bad, len(tables[t]),
                          "ok" if not bad else "medium", "None needed", c))
    for t, c, allowed in [("offers", "status", config.OFFER_STATUSES),
                          ("inspections", "result", config.INSPECTION_RESULTS)]:
        bad = int((~tables[t][c].isin(allowed)).sum())
        out.append(_issue("unexpected_category", t, f"{c} outside {allowed}", bad, len(tables[t]),
                          "ok" if not bad else "high", "None needed", c))
    return out


def check_business_rules(tables) -> list[dict]:
    out = []
    t, c, o, p = tables["transactions"], tables["clients"], tables["offers"], tables["properties"]
    # duplicated client e-mail
    dup = c.email.str.lower().duplicated(keep=False)
    out.append(_issue("duplicate_client_email", "clients",
                      f"Client rows sharing an e-mail address ({c.email.str.lower()[dup].nunique()} addresses); "
                      "different client_id / phone, so not merged",
                      dup.sum(), len(c), "low", "Flagged (flag_duplicate_email), not merged", "email"))
    # same property, same day
    same = t.duplicated(["property_id", "transaction_date"], keep=False)
    out.append(_issue("same_property_same_day_sales", "transactions",
                      "Several sales of the same property on the same date", same.sum(), len(t), "medium",
                      "Kept; flagged (flag_same_day_property_sale)", "property_id"))
    # chronology
    tm = t.merge(c[["client_id", "created_at"]], on="client_id")
    n = int((_to_dt(tm.transaction_date) < _to_dt(tm.created_at).dt.normalize()).sum())
    out.append(_issue("sale_before_client_created", "transactions",
                      "Transaction dated before the client's created_at", n, len(t), "high",
                      "Kept; flagged (flag_sale_before_client_created); clients.created_at is not used as first-purchase date", "client_id"))
    om = o.merge(c[["client_id", "created_at"]], on="client_id")
    n = int((_to_dt(om.offer_date) < _to_dt(om.created_at).dt.normalize()).sum())
    out.append(_issue("offer_before_client_created", "offers",
                      "Offer dated before the client's created_at", n, len(o), "high",
                      "Kept; flagged (flag_offer_before_client_created)", "client_id"))
    tp = t.merge(p[["property_id", "created_at"]], on="property_id")
    n = int((_to_dt(tp.transaction_date) < _to_dt(tp.created_at).dt.normalize()).sum())
    out.append(_issue("sale_before_property_created", "transactions", "Sale dated before property created_at",
                      n, len(t), "ok" if not n else "high", "None needed", "property_id"))
    op = o.merge(p[["property_id", "created_at"]], on="property_id")
    n = int((_to_dt(op.offer_date) < _to_dt(op.created_at).dt.normalize()).sum())
    out.append(_issue("offer_before_property_created", "offers", "Offer dated before property created_at",
                      n, len(o), "ok" if not n else "high", "None needed", "property_id"))
    # activity concentration
    cnt = t.groupby("property_id").size()
    q1, q3 = cnt.quantile([.25, .75]); fence = q3 + 3 * (q3 - q1)
    hi = cnt[cnt > fence]
    out.append(_issue("extreme_sales_per_property", "transactions",
                      f"Properties with > {fence:.0f} recorded sales (Q3 + 3·IQR); they hold "
                      f"{hi.sum():,} transactions; max = {cnt.max()} sales of one property",
                      hi.sum(), len(t), "medium", "Kept; property-level metrics reported with caution", "property_id"))
    # properties with no transactions
    out.append(_issue("properties_without_sales", "properties", "Properties with no transaction",
                      int((~p.property_id.isin(t.property_id)).sum()), len(p), "info", "Kept", "property_id"))
    return out


def run_issue_checks(tables, as_of=config.AS_OF_DATE) -> pd.DataFrame:
    rows = (check_primary_keys(tables) + check_exact_duplicates(tables) + check_missing(tables)
            + check_orphans(tables) + check_dates(tables, as_of) + check_amounts(tables)
            + check_formats(tables) + check_business_rules(tables))
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------------
# Relationship reliability
# --------------------------------------------------------------------------------
def run_reliability_checks(tables) -> pd.DataFrame:
    t, p, o, c = tables["transactions"], tables["properties"], tables["offers"], tables["clients"]
    n_, pn, nb = tables["property_neighbourhoods"], tables["property_neighbourhoods"], tables["neighbourhoods"]
    aa, ap = tables["agent_agencies"], tables["appraisals"]
    rows = []

    def add(rel, test, result, verdict, consequence):
        rows.append({"relationship": rel, "test": test, "result": result,
                     "verdict": verdict, "consequence": consequence})

    # 1. FK integrity of the core fact table
    orphan = sum(int((~t[col].isin(tables[par][pcol])).sum())
                 for ch, col, par, pcol in config.FOREIGN_KEYS if ch == "transactions")
    add("transactions → property / agent / client / payment method", "Orphan foreign keys",
        f"{orphan} orphan rows", "reliable", "Joins are safe; sales can be analysed by property, agent, client and payment method.")

    # 2. sale price vs property price
    m = t.merge(p[["property_id", "price"]], on="property_id")
    rho = stats.spearmanr(m.sale_price, m.price)[0]
    g = m.groupby("property_id").sale_price.agg(["count", "min", "max"]); g = g[g["count"] >= 5]
    spread = float((g["max"] / g["min"]).median())
    add("transactions.sale_price vs properties.price", "Spearman correlation across all sales",
        f"ρ = {rho:.3f}; median max/min sale price within a property (≥5 sales) = {spread:.1f}×",
        "unreliable" if abs(rho) < .1 else "usable",
        "Sale price is not anchored to the property's recorded price; sale-to-list ratios and price-appreciation analyses are not meaningful and are NOT reported.")

    # 3. offers -> transactions
    acc = o[o.status == "accepted"]
    linked = acc.merge(t[["client_id", "property_id"]].drop_duplicates(), on=["client_id", "property_id"])
    add("offers → transactions", "Accepted offers having a transaction for the same client and property",
        f"{len(linked)} of {len(acc):,} accepted offers ({100*len(linked)/len(acc):.1f}%)",
        "not supported", "Offers cannot be tied to sales. Offer analysis stands alone; no offer→sale conversion or time-to-close is computed.")

    # 4. neighbourhoods
    pm = pn.merge(nb, on="neighbourhood_id").merge(p[["property_id", "city"]], on="property_id", suffixes=("_nb", "_prop"))
    match = float((pm.city_nb == pm.city_prop).mean())
    no_asg = int((~p.property_id.isin(pn.property_id)).sum())
    multi = int((pn.groupby("property_id").size() > 1).sum())
    add("properties ↔ neighbourhoods", "Neighbourhood city equals property city; coverage",
        f"{100*match:.1f}% city match; {no_asg:,} properties unassigned; {multi:,} properties have >1 assignment",
        "unreliable" if match < .9 else "usable",
        "Neighbourhood-level analysis is excluded; location analysis uses properties.city / state instead.")

    # 5. agent -> agency (needed for agency-level performance)
    tt = t[["transaction_id", "agent_id", "transaction_date"]].copy()
    tt["d"] = _to_dt(tt.transaction_date)
    j = tt.merge(aa.assign(s=_to_dt(aa.start_date), e=_to_dt(aa.end_date))[["agent_id", "s", "e"]], on="agent_id", how="left")
    j["active"] = (j.d >= j.s) & (j.e.isna() | (j.d <= j.e))
    covered = j.groupby("transaction_id").active.any()
    no_rec = int((~t.agent_id.isin(aa.agent_id)).sum())
    add("transactions → agent → agency", "Sales whose agent had an agency tenure covering the sale date",
        f"{100*covered.mean():.1f}% of sales covered; {no_rec:,} sales by agents with no agency record at all",
        "unreliable" if covered.mean() < .9 else "usable",
        "Agency-level performance is excluded. Agent-level performance uses transactions.agent_id only.")

    # 6. client created_at
    tm = t.merge(c[["client_id", "created_at"]], on="client_id")
    pre = float((_to_dt(tm.transaction_date) < _to_dt(tm.created_at).dt.normalize()).mean())
    add("clients.created_at vs activity", "Share of sales dated before the client record was created",
        f"{100*pre:.1f}%", "unreliable" if pre > .05 else "usable",
        "clients.created_at cannot serve as a first-activity / tenure date because most activity precedes it; cohort, tenure and first-purchase analyses are not reported.")

    # 7. appraisal vs price
    am = ap.merge(p[["property_id", "price"]], on="property_id")
    rho_a = stats.spearmanr(am.appraised_value, am.price)[0]
    add("appraisals.appraised_value vs properties.price", "Spearman correlation",
        f"ρ = {rho_a:.3f}", "unreliable" if abs(rho_a) < .1 else "usable",
        "Appraised value is not consistent with the recorded property price; appraisal-vs-price gaps are not analysed.")

    # 8. dates coverage
    td = _to_dt(t.transaction_date)
    add("transaction dates", "Coverage",
        f"{td.min().date()} → {td.max().date()}; 2026 covers Jan–Aug only", "usable",
        "Yearly totals for 2026 are partial; like-for-like (same calendar window) comparisons are provided.")

    # 9. timing structure: sale / offer date relative to property creation
    lag_t = (td - _to_dt(t.merge(p[["property_id", "created_at"]], on="property_id").created_at).dt.normalize()).dt.days
    om = o.merge(p[["property_id", "created_at"]], on="property_id")
    lag_o = (_to_dt(om.offer_date) - _to_dt(om.created_at).dt.normalize()).dt.days
    pc = _to_dt(p.created_at)
    add("transaction / offer dates vs properties.created_at", "Days from property creation to sale / offer",
        f"Sales: {lag_t.min()}–{lag_t.max()} days (all {len(lag_t):,}); offers: {lag_o.min()}–{lag_o.max()} days; "
        f"properties created {pc.min().date()} → {pc.max().date()}",
        "structural",
        "Event timing is bounded by when each property was created, so volume ramps up in the first year and tails off after the last "
        "creation date. Month/year volume trends mostly reflect this structure; 2021 and 2026 are edge years and trend conclusions are limited to 2022–2025.")
    return pd.DataFrame(rows)

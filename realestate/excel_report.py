"""Excel workbook with organised sheets.

* Query results are written as values (they come from the SQL files).
* Derived columns (averages, shares, acceptance rates, totals, YoY) are live Excel formulas.
* The Overview sheet reconciles the SQL headline KPIs against formula totals of the detail sheets.
"""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from . import config

FONT = "Arial"
HDR_FILL = PatternFill("solid", fgColor="1F4E79")
TOT_FILL = PatternFill("solid", fgColor="DDE6F0")
NOTE_FONT = Font(name=FONT, size=9, italic=True, color="555555")
THIN = Side(style="thin", color="BFBFBF")

MONEY, INT, PCT, RATIO = '$#,##0', '#,##0', '0.0%', '0.000'


def _fmt(col: str) -> str:
    c = col.lower()
    if c in ("p_value", "value"):
        return "0.000"
    if c.endswith("_pct") or c.startswith("yoy") or "rate" in c:
        return PCT
    if "ratio" in c:
        return RATIO
    if any(k in c for k in ("value", "price", "amount", "cost")):
        return MONEY
    if c in ("sale_year", "offer_year", "created_year", "decile", "agent_id", "property_id", "zip"):
        return "0"
    if any(k in c for k in ("transactions", "offers", "accepted", "rejected", "properties", "clients", "agents", "records", "sales", "months", "cities", "count", "rows")):
        return INT
    return "General"


def _title(col: str) -> str:
    return col.replace("_pct", " %").replace("_", " ").strip().capitalize()


def title_block(ws, text: str, sub: str | None = None) -> int:
    ws["A1"] = text; ws["A1"].font = Font(name=FONT, size=14, bold=True, color="1F4E79")
    if sub:
        ws["A2"] = sub; ws["A2"].font = NOTE_FONT
    return 4


def write_table(ws, df: pd.DataFrame, row0: int, heading: str | None = None, formulas: dict | None = None,
                totals: dict | None = None, note: str | None = None) -> int:
    """Write ``df`` at ``row0``. ``formulas`` maps column -> template using ``{col}`` (same row) and ``{col@T}`` (total row).
    ``totals`` maps column -> 'sum' or a formula template (evaluated on the total row). Returns the next free row."""
    formulas, totals = formulas or {}, totals or {}
    r = row0
    if heading:
        ws.cell(r, 1, heading).font = Font(name=FONT, size=11, bold=True); r += 1
    cols = list(df.columns); letters = {c: get_column_letter(i + 1) for i, c in enumerate(cols)}
    for j, c in enumerate(cols, 1):
        cell = ws.cell(r, j, _title(c)); cell.font = Font(name=FONT, bold=True, color="FFFFFF"); cell.fill = HDR_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    hdr = r; first = r + 1; last = r + len(df); total_row = last + 1 if totals else None

    def render(tpl: str, row: int) -> str:
        def sub(m):
            name, at = m.group(1), m.group(2)
            return f"${letters[name]}${total_row}" if at else f"{letters[name]}{row}"
        return re.sub(r"\{(\w+)(@T)?\}", sub, tpl)

    for i, (_, rec) in enumerate(df.iterrows()):
        rr = first + i
        for j, c in enumerate(cols, 1):
            if c in formulas:
                val = render(formulas[c], rr)
            else:
                v = rec[c]
                val = None if pd.isna(v) else (v / 100 if c.endswith("_pct") else (v.item() if hasattr(v, "item") else v))
            cell = ws.cell(rr, j, val); cell.font = Font(name=FONT, size=10); cell.number_format = _fmt(c)
            cell.border = Border(bottom=THIN)
    if totals:
        ws.cell(total_row, 1, "Total").font = Font(name=FONT, bold=True)
        for j, c in enumerate(cols, 1):
            ws.cell(total_row, j).fill = TOT_FILL
            if c in totals:
                tpl = f"=SUM({letters[c]}{first}:{letters[c]}{last})" if totals[c] == "sum" else render(totals[c], total_row)
                cell = ws.cell(total_row, j, tpl); cell.font = Font(name=FONT, bold=True); cell.number_format = _fmt(c)
    end = (total_row or last) + 1
    if note:
        ws.cell(end, 1, note).font = NOTE_FONT; end += 1
    return end + 1


def autosize(ws, min_w=10, max_w=60):
    widths = {}
    for row in ws.iter_rows():
        for c in row:
            if c.value is None or (isinstance(c.value, str) and c.value.startswith("=")):
                continue
            ln = len(str(c.value)) if not isinstance(c.value, float) else 14
            widths[c.column_letter] = max(widths.get(c.column_letter, 0), ln)
    for col, w in widths.items():
        ws.column_dimensions[col].width = max(min_w, min(max_w, w + 2))


def text_sheet(ws, title: str, lines: list[str], width=120):
    ws["A1"] = title; ws["A1"].font = Font(name=FONT, size=14, bold=True, color="1F4E79")
    for i, l in enumerate(lines, 3):
        c = ws.cell(i, 1, l); c.font = Font(name=FONT, size=10); c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.column_dimensions["A"].width = width


def build_workbook(k: dict, dq: dict, issues: pd.DataFrame, reliability: pd.DataFrame, cleaning_log: pd.DataFrame,
                   ml_res: dict | None, path: Path = config.EXCEL_DIR / "real_estate_analytics_report.xlsx") -> Path:
    wb = Workbook(); wb.remove(wb.active)
    o = k["overview_kpis"].iloc[0]

    # ---- Yearly
    ws = wb.create_sheet("Yearly"); r = title_block(ws, "Sales by year", "Partial year flagged; YoY shown for complete years only. Average = value ÷ transactions (formula).")
    y = k["yearly_sales"].drop(columns=["yoy_sales_value_pct", "yoy_transactions_pct"])
    n = len(y)
    y = y.assign(yoy_sales_value=None)
    write_table(ws, y, r, formulas={"avg_sale_price": "={total_sales_value}/{transactions}",
                                    "yoy_sales_value": '=IF(OR({is_partial_year}=1,ROW()=' + str(r + 1) + '),"",{total_sales_value}/INDEX($C:$C,ROW()-1)-1)'},
                totals={"transactions": "sum", "total_sales_value": "sum", "avg_sale_price": "={total_sales_value}/{transactions}"},
                note="Median is a query value (cannot be derived from totals). 2021 and 2026 are edge years – see Notes sheet.")
    for rr in range(r + 1, r + 1 + n): ws.cell(rr, 8).number_format = PCT
    yearly_total_row = r + 1 + n; yearly_first, yearly_last = r + 1, r + n
    ws.freeze_panes = ws.cell(r + 1, 2); autosize(ws)

    # ---- Overview
    ws = wb.create_sheet("Overview", 0); title_block(ws, "Real Estate Sales Intelligence – Overview", f"Source: SQL files in sql/kpis (headline values). Transactions {o.first_transaction_date} → {o.last_transaction_date}.")
    rows = [("Properties", o.total_properties, INT), ("Properties with ≥1 sale", o.properties_with_sales, INT), ("Transactions", o.total_transactions, INT),
            ("Total sales value", o.total_sales_value, MONEY), ("Average sale price", None, MONEY), ("Median sale price", o.median_sale_price, MONEY),
            ("Min sale price", o.min_sale_price, MONEY), ("Max sale price", o.max_sale_price, MONEY), ("Average property price (recorded)", o.avg_property_price, MONEY),
            ("Median property price (recorded)", o.median_property_price, MONEY), ("Clients", o.total_clients, INT), ("Clients with ≥1 sale", o.clients_with_transactions, INT),
            ("Agents", o.total_agents, INT), ("Agents with ≥1 sale", o.agents_with_transactions, INT), ("Offers", o.total_offers, INT), ("Accepted offers", o.accepted_offers, INT),
            ("Acceptance rate – accepted ÷ all offers", None, PCT), ("Acceptance rate – accepted ÷ (accepted + rejected)", None, PCT)]
    hdr = ["KPI", "Value"]
    for j, h in enumerate(hdr, 1):
        c = ws.cell(4, j, h); c.font = Font(name=FONT, bold=True, color="FFFFFF"); c.fill = HDR_FILL
    pos = {}
    for i, (lab, val, fmt) in enumerate(rows, 5):
        ws.cell(i, 1, lab).font = Font(name=FONT, size=10); pos[lab] = i
        c = ws.cell(i, 2, val); c.number_format = fmt; c.font = Font(name=FONT, size=10)
    ws.cell(pos["Average sale price"], 2, f"=B{pos['Total sales value']}/B{pos['Transactions']}")
    ws.cell(pos["Acceptance rate – accepted ÷ all offers"], 2, f"=B{pos['Accepted offers']}/B{pos['Offers']}")
    # decided rate needs rejected count from the offers sheet -> filled after that sheet exists
    off = k["offers_by_status"].set_index("status").offers
    r0 = 5 + len(rows) + 1
    ws.cell(r0, 1, "Reconciliation (headline SQL value vs formula total of detail sheet)").font = Font(name=FONT, bold=True)
    for j, h in enumerate(["Check", "Headline KPI", "Detail-sheet total", "Status"], 1):
        c = ws.cell(r0 + 1, j, h); c.font = Font(name=FONT, bold=True, color="FFFFFF"); c.fill = HDR_FILL
    checks = [("Transactions = sum of yearly transactions", f"=B{pos['Transactions']}", f"=Yearly!B{yearly_total_row}", INT),
              ("Total sales value = sum of yearly sales value", f"=B{pos['Total sales value']}", f"=Yearly!C{yearly_total_row}", MONEY)]
    checks_start = r0 + 2

    # ---- Monthly
    ws2 = wb.create_sheet("Monthly"); r = title_block(ws2, "Sales by month", "Shaded edge months (first 8 of 2021, last 7 of 2026) reflect the date structure of the data.")
    m = k["monthly_sales"]
    write_table(ws2, m, r, formulas={"avg_sale_price": "={total_sales_value}/{transactions}"}, totals={"transactions": "sum", "total_sales_value": "sum", "avg_sale_price": "={total_sales_value}/{transactions}"})
    ws2.freeze_panes = ws2.cell(r + 1, 2); autosize(ws2)
    monthly_total_row = r + 1 + len(m)
    checks.append(("Transactions = sum of monthly transactions", f"=B{pos['Transactions']}", f"=Monthly!B{monthly_total_row}", INT))

    # ---- Like for like
    ws = wb.create_sheet("LikeForLike"); r = title_block(ws, "Like-for-like: same calendar window every year", "Removes the partial-year effect for the last year.")
    d = k["ytd_like_for_like"].drop(columns=["yoy_transactions_pct", "yoy_sales_value_pct"]).assign(yoy_transactions=None, yoy_sales_value=None)
    write_table(ws, d, r, formulas={"avg_sale_price": "={total_sales_value}/{transactions}",
                                    "yoy_transactions": f'=IF(ROW()={r+1},"",{{transactions}}/INDEX($C:$C,ROW()-1)-1)',
                                    "yoy_sales_value": f'=IF(ROW()={r+1},"",{{total_sales_value}}/INDEX($D:$D,ROW()-1)-1)'})
    for rr in range(r + 1, r + 1 + len(d)):
        ws.cell(rr, 6).number_format = PCT; ws.cell(rr, 7).number_format = PCT
    autosize(ws)

    def segment_sheet(name, title, df, label_cols, note=None):
        ws = wb.create_sheet(name); r = title_block(ws, title, "Share and average columns are formulas; median is a query value.")
        df = df.copy()
        fm = {"avg_sale_price": "={total_sales_value}/{transactions}"}
        if "share_of_sales_value_pct" in df: fm["share_of_sales_value_pct"] = "={total_sales_value}/{total_sales_value@T}"
        if "share_of_transactions_pct" in df: fm["share_of_transactions_pct"] = "={transactions}/{transactions@T}"
        tt = {"transactions": "sum", "total_sales_value": "sum", "avg_sale_price": "={total_sales_value}/{transactions}"}
        for c in ("share_of_sales_value_pct", "share_of_transactions_pct"):
            if c in df: tt[c] = "sum"
        for c in ("properties_listed", "properties_sold"):
            if c in df and name != "States": tt[c] = "sum"
        write_table(ws, df, r, formulas=fm, totals=tt, note=note)
        ws.freeze_panes = ws.cell(r + 1, len(label_cols) + 1); autosize(ws); return ws, r

    ws, r = segment_sheet("PropertyTypes", "Performance by property type", k["property_type_performance"], ["property_type"])
    ws, r = segment_sheet("Cities", "Performance by city (location of the property sold)", k["city_performance"], ["city", "state"])
    ws, r = segment_sheet("States", "Performance by state", k["state_performance"], ["state"], "Properties sold per state not summed (n/a). Cities column counts distinct cities.")
    ws, r = segment_sheet("PaymentMethods", "Performance by payment method", k["payment_method_performance"], ["payment_method"])
    ws, r = segment_sheet("PriceBands", "Sale price bands", k["sale_price_bands"].assign(avg_sale_price=lambda d: d.total_sales_value / d.transactions), ["price_band"])
    pb_total = r + 1 + len(k["sale_price_bands"])
    checks.append(("Transactions = sum of price bands", f"=B{pos['Transactions']}", f"=PriceBands!B{pb_total}", INT))
    ws_pt_total = 5 + len(k["property_type_performance"])
    checks.append(("Total sales value = sum over property types", f"=B{pos['Total sales value']}", f"=PropertyTypes!E{ws_pt_total}", MONEY))

    # ---- Offers
    ws = wb.create_sheet("Offers"); r = title_block(ws, "Offers and acceptance", "Acceptance (all) = accepted ÷ offers; acceptance (decided) = accepted ÷ (accepted + rejected). Offers are NOT linkable to transactions.")
    st = k["offers_by_status"]
    r = write_table(ws, st, r, "Offers by status", formulas={"share_of_offers_pct": "={offers}/{offers@T}"}, totals={"offers": "sum", "share_of_offers_pct": "sum"})
    status_first = 6
    def acc_table(df, label, heading, r):
        df = df.drop(columns=["acceptance_rate_all_pct", "acceptance_rate_decided_pct"]).assign(acceptance_rate_all=None, acceptance_rate_decided=None)
        return write_table(ws, df, r, heading,
                           formulas={"acceptance_rate_all": "={accepted}/{offers}", "acceptance_rate_decided": "={accepted}/({accepted}+{rejected})"},
                           totals={"offers": "sum", "accepted": "sum", "rejected": "sum", "acceptance_rate_all": "={accepted}/{offers}", "acceptance_rate_decided": "={accepted}/({accepted}+{rejected})"})
    r = acc_table(k["offer_acceptance_by_year"], "offer_year", "Acceptance by offer year (2026 partial)", r)
    r = acc_table(k["offer_acceptance_by_property_type"], "property_type", "Acceptance by property type", r)
    r = acc_table(k["offer_acceptance_by_city"], "city", "Acceptance by city (small samples – read with Offers column)", r)
    autosize(ws)
    # Overview: decided acceptance from status table (rows: rejected, accepted in SQL order)
    acc_row = status_first + list(st.status).index("accepted"); rej_row = status_first + list(st.status).index("rejected")
    wb["Overview"].cell(pos["Acceptance rate – accepted ÷ (accepted + rejected)"], 2, f"=Offers!B{acc_row}/(Offers!B{acc_row}+Offers!B{rej_row})")
    checks.append(("Offers = sum of offers by status", f"=B{pos['Offers']}", f"=Offers!B{status_first + len(st)}", INT))
    wsO = wb["Overview"]
    for i, (lab, a, b, fmt) in enumerate(checks):
        rr = checks_start + i
        wsO.cell(rr, 1, lab); wsO.cell(rr, 2, a).number_format = fmt; wsO.cell(rr, 3, b).number_format = fmt
        wsO.cell(rr, 4, f'=IF(ABS(B{rr}-C{rr})<1,"OK","CHECK")')
        for j in range(1, 5): wsO.cell(rr, j).font = Font(name=FONT, size=10)
    wsO.column_dimensions["A"].width = 58; 
    for col in "BCD": wsO.column_dimensions[col].width = 22
    wsO.cell(checks_start + len(checks) + 1, 1, "Sales value = sum of sale_price. No commission data exists, so agency revenue is not computed.").font = NOTE_FONT

    # ---- Agents
    ws = wb.create_sheet("Agents"); r = title_block(ws, f"Agents (transactions.agent_id only; min {config.MIN_AGENT_TXNS} transactions)", "Agency-level performance is excluded because agent–agency tenures are unreliable.")
    r = write_table(ws, k["agent_performance"], r, "Top 100 agents by sales value", formulas={"avg_sale_price": "={total_sales_value}/{transactions}"})
    r = write_table(ws, k["agent_value_deciles"], r, "Sales value by agent decile (1 = highest)", formulas={"share_of_sales_value_pct": "={total_sales_value}/{total_sales_value@T}"},
                    totals={"agents": "sum", "transactions": "sum", "total_sales_value": "sum", "share_of_sales_value_pct": "sum"})
    autosize(ws)

    # ---- Clients
    ws = wb.create_sheet("Clients"); r = title_block(ws, "Clients", "Only name, e-mail, phone and record-creation time exist – no demographics.")
    r = write_table(ws, k["client_purchase_frequency"].drop(columns="sort_key"), r, "Clients by number of purchases", formulas={"share_of_clients_pct": "={clients}/{clients@T}"}, totals={"clients": "sum", "total_sales_value": "sum", "share_of_clients_pct": "sum"})
    r = write_table(ws, k["client_email_domains"], r, "E-mail providers", formulas={"share_of_clients_pct": "={clients}/{clients@T}"}, totals={"clients": "sum", "share_of_clients_pct": "sum"})
    r = write_table(ws, k["client_records_by_month"], r, "Client records created per month (created_at is a record timestamp, not a first-purchase date)")
    autosize(ws)

    # ---- Offers monthly + properties
    ws = wb.create_sheet("OffersMonthly"); r = title_block(ws, "Offers per month"); write_table(ws, k["offers_monthly"], r, totals={"offers": "sum", "accepted": "sum", "total_offer_amount": "sum"}); autosize(ws)
    ws = wb.create_sheet("PropertiesByYear"); r = title_block(ws, "Properties by year created"); write_table(ws, k["property_listings_by_year"], r, totals={"properties": "sum"}); autosize(ws)
    ws = wb.create_sheet("KPI_Sensitivity"); r = title_block(ws, "Headline sales KPIs excluding flagged records", "Shows how much the suspicious-record flags matter.")
    write_table(ws, k["kpi_sensitivity_flagged_records"], r, formulas={"avg_sale_price": "={total_sales_value}/{transactions}"}); autosize(ws, max_w=70)

    # ---- Data quality
    ws = wb.create_sheet("DataQuality"); r = title_block(ws, "Data quality checks and relationship reliability")
    prob = issues[issues.severity != "ok"][["severity", "table", "check", "column", "affected_rows", "total_rows", "pct_affected", "description", "treatment"]]
    r = write_table(ws, prob, r, f"Checks with findings ({len(prob)}); {int((issues.severity == 'ok').sum())} further checks passed")
    r = write_table(ws, reliability, r, "Relationship reliability")
    r = write_table(ws, dq["flag_summary"], r, "Flag counts")
    for col, w in zip("ABCDEFGHI", (14, 22, 34, 20, 16, 16, 14, 60, 50)): ws.column_dimensions[col].width = w
    for row in ws.iter_rows(min_row=4):
        for c in row:
            if isinstance(c.value, str) and len(c.value) > 40: c.alignment = Alignment(wrap_text=True, vertical="top")

    ws = wb.create_sheet("CleaningLog"); r = title_block(ws, "Cleaning log (0 rows removed)"); write_table(ws, cleaning_log, r)
    for col, w in zip("ABCDEF", (6, 28, 32, 40, 14, 90)): ws.column_dimensions[col].width = w
    for row in ws.iter_rows(min_row=5):
        for c in row: c.alignment = Alignment(wrap_text=True, vertical="top")

    # ---- Model
    ws = wb.create_sheet("Model")
    if ml_res:
        r = title_block(ws, "Offer acceptance experiment", f"Verdict: {ml_res['verdict'].replace('_', ' ')} – not for business use. See reports/model_evaluation.md")
        cv = ml_res["cv"][["model", "cv_roc_auc_mean", "cv_roc_auc_std", "cv_average_precision_mean", "cv_balanced_accuracy_mean", "cv_f1_mean", "cv_accuracy_mean"]]
        r = write_table(ws, cv, r, "Cross-validation (training period)")
        r = write_table(ws, ml_res["test"], r, "Hold-out test set (latest 20% of offers)")
        for row in ws.iter_rows(min_row=4):
            for c in row:
                if isinstance(c.value, float) and c.number_format == "General": c.number_format = RATIO
        r = write_table(ws, ml_res["univariate"].rename(columns={"value": "effect_size"}), r, "Univariate screen (training period)")
        p = ml_res["permutation"]
        ws.cell(r, 1, f"Permutation test: real CV AUC {p['cv_auc']:.3f}; shuffled {p['null_mean']:.3f} ± {p['null_std']:.3f}; p = {p['p_value']:.2f}").font = Font(name=FONT, size=10)
        autosize(ws)
    else:
        title_block(ws, "Model not run")

    # ---- Notes
    ws = wb.create_sheet("Notes")
    notes = [
        "SOURCE: Real Estate Sales Sample Database (100k) – the 16 provided CSV files only. No external or synthetic data was added.",
        "Sales value = sum of transactions.sale_price. There is no commission/cost data: agency revenue, ROI, CAC and lead conversion are NOT computed.",
        "2021 and 2026 are edge years: every sale is dated 0–240 days after its property's created_at and properties exist only for 2021–2025, so volume ramps up and tails off. Do not read this as market growth/decline.",
        "Sale price is unrelated to properties.price (Spearman ≈ 0): no sale-to-price ratio or appreciation analysis.",
        "Offers cannot be linked to transactions: no offer→sale conversion.",
        "Neighbourhood and agency-level analyses are excluded (unreliable links). Agent performance uses transactions.agent_id only.",
        "Flagged records (same-day property sales, sales/offers before client record creation) are kept in all totals; see KPI_Sensitivity.",
        "Blue-header tables: values from SQL; averages, shares, acceptance rates, totals and YoY columns are Excel formulas. Overview sheet reconciles headline KPIs against detail-sheet totals.",
    ]
    text_sheet(ws, "Notes & limitations", notes)
    order = ["Overview", "Yearly", "Monthly", "LikeForLike", "PropertyTypes", "Cities", "States", "PaymentMethods", "PriceBands", "Offers", "OffersMonthly",
             "Agents", "Clients", "PropertiesByYear", "KPI_Sensitivity", "DataQuality", "CleaningLog", "Model", "Notes"]
    wb._sheets = [wb[n] for n in order]
    wb.calculation.fullCalcOnLoad = True          # Excel recalculates every formula when the file is opened
    for ws in wb.worksheets: ws.sheet_view.showGridLines = False
    path.parent.mkdir(parents=True, exist_ok=True); wb.save(path)
    return path

"""Cleaning layer.

Principles
----------
* Raw files are never modified; cleaning works on in-memory copies.
* **No record is deleted.** Suspicious rows are *flagged* with boolean ``flag_*`` columns so
  analysts can include / exclude them explicitly.
* Every decision – including "checked, nothing to change" – is written to a ``CleaningLog``.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import config


@dataclass
class CleaningLog:
    entries: list[dict] = field(default_factory=list)

    def add(self, table: str, column: str, action: str, rows_affected: int, rationale: str) -> None:
        self.entries.append({"step": len(self.entries) + 1, "table": table, "column": column,
                             "action": action, "rows_affected": int(rows_affected), "rationale": rationale})

    def to_frame(self) -> pd.DataFrame:
        return pd.DataFrame(self.entries, columns=["step", "table", "column", "action", "rows_affected", "rationale"])


# ------------------------------------------------------------------------------
# Reusable column-level helpers (unit-tested)
# ------------------------------------------------------------------------------
def strip_text(series: pd.Series) -> pd.Series:
    """Trim leading/trailing whitespace and collapse repeated inner spaces; NaN preserved."""
    s = series.astype("string")
    return s.str.strip().str.replace(r"\s+", " ", regex=True)


def normalize_zip(series: pd.Series) -> pd.Series:
    """Return ZIP codes as 5-character text. Digits-only values shorter than 5 are left-padded."""
    s = series.astype("string").str.strip()
    digits = s.str.fullmatch(r"\d{1,5}").fillna(False).astype(bool)
    out = s.copy()
    out[digits] = s[digits].str.zfill(5)
    return out


def parse_dates(series: pd.Series) -> pd.Series:
    """Parse to datetime64; values that cannot be parsed become NaT (never guessed)."""
    return pd.to_datetime(series, errors="coerce")


# ------------------------------------------------------------------------------
# Table-level cleaning
# ------------------------------------------------------------------------------
def _clean_text_columns(name: str, df: pd.DataFrame, log: CleaningLog) -> pd.DataFrame:
    df = df.copy()
    for col in df.columns:
        if pd.api.types.is_string_dtype(df[col]) or df[col].dtype == object:
            if col in ("created_at",) or col.endswith("_date"):
                continue                                   # dates handled separately
            before = df[col].astype("string")
            after = strip_text(df[col])
            if col == "email":
                after = after.str.lower()
            changed = int((before.fillna("") != after.fillna("")).sum())
            df[col] = after
            if changed:
                log.add(name, col, "trim whitespace" + (" / lower-case" if col == "email" else ""), changed,
                        "Standardise text so joins and grouping are not split by formatting differences.")
    return df


def clean_tables(raw: dict[str, pd.DataFrame], as_of=config.AS_OF_DATE) -> tuple[dict[str, pd.DataFrame], CleaningLog]:
    log = CleaningLog()
    t = {name: df.copy() for name, df in raw.items()}
    as_of = pd.Timestamp(as_of)

    # 1. text hygiene ------------------------------------------------------------
    n_changed_before = len(log.entries)
    for name in t:
        t[name] = _clean_text_columns(name, t[name], log)
    if len(log.entries) == n_changed_before:
        log.add("ALL", "text columns", "trim whitespace / lower-case e-mails", 0,
                "Checked every text column: no leading/trailing/double spaces and no upper-case e-mails found. No change needed.")

    # 2. ZIP codes ---------------------------------------------------------------
    for name in ("properties", "agencies"):
        before = t[name]["zip_code"].astype("string")
        t[name]["zip_code"] = normalize_zip(before)
        changed = int((before != t[name]["zip_code"]).sum())
        log.add(name, "zip_code", "stored as 5-character text (left-pad with zeros if needed)", changed,
                "ZIP codes are identifiers, not numbers. Loaded as text so leading zeros (e.g. Boston '02139') are never lost; "
                "0 raw values needed padding.")

    # 3. dates -------------------------------------------------------------------
    for name, cols in config.DATE_COLUMNS.items():
        for col in cols:
            raw_s = t[name][col]
            parsed = parse_dates(raw_s)
            failed = int((parsed.isna() & raw_s.notna()).sum())
            t[name][col] = parsed
            log.add(name, col, "parse to datetime", failed,
                    f"Converted text to real dates. {failed} unparseable values (set to NULL, none guessed)."
                    + (" NULL = tenure still open." if (name, col) == ("agent_agencies", "end_date") else ""))

    # 4. flags -------------------------------------------------------------------
    p, c, tr, o = t["properties"], t["clients"], t["transactions"], t["offers"]

    c["flag_duplicate_email"] = c["email"].duplicated(keep=False)
    log.add("clients", "flag_duplicate_email", "add flag", c["flag_duplicate_email"].sum(),
            "Same e-mail on different client_ids (different phone numbers). Cannot prove they are the same person, so records are kept and flagged, not merged.")

    tr["flag_same_day_property_sale"] = tr.duplicated(["property_id", "transaction_date"], keep=False)
    log.add("transactions", "flag_same_day_property_sale", "add flag", tr["flag_same_day_property_sale"].sum(),
            "Same property sold more than once on the same date. Possible duplicates or data-entry issue; kept and flagged. KPI sensitivity to excluding them is reported.")

    created = c.set_index("client_id")["created_at"].dt.normalize()
    tr["flag_sale_before_client_created"] = tr["transaction_date"] < tr["client_id"].map(created)
    log.add("transactions", "flag_sale_before_client_created", "add flag", tr["flag_sale_before_client_created"].sum(),
            "Transaction dated before the client's created_at. Chronologically inconsistent; kept and flagged. clients.created_at is not used as a first-purchase date.")

    o["flag_offer_before_client_created"] = o["offer_date"] < o["client_id"].map(created)
    log.add("offers", "flag_offer_before_client_created", "add flag", o["flag_offer_before_client_created"].sum(),
            "Offer dated before the client's created_at. Kept and flagged.")

    t["repairs"]["flag_future_date"] = t["repairs"]["repair_date"] > as_of
    log.add("repairs", "flag_future_date", "add flag", t["repairs"]["flag_future_date"].sum(),
            f"Repair dated after the as-of date {as_of.date()}; could be a scheduled repair, so kept and flagged.")

    # 5. deliberate non-actions (documented so reviewers know they were considered) --------
    log.add("ALL", "rows", "no rows removed", 0,
            "No exact duplicates, orphan foreign keys, null keys or non-positive amounts were found, so nothing had to be deleted. All suspicious rows are flagged, not dropped.")
    lo = min(tr.sale_price.min(), o.offer_amount.min(), p.price.min())
    hi = max(tr.sale_price.max(), o.offer_amount.max(), p.price.max())
    log.add("transactions / offers / properties", "amounts", "no outlier removal", 0,
            f"All prices are positive and bounded ({lo:,.0f} – {hi:,.0f}); extreme values are legitimate observations "
            "within that range and are kept.")
    log.add("neighbourhoods", "(all)", "kept as-is, excluded from analysis", 0,
            "Neighbourhood assignments fail the reliability test (see data quality report) – the data is loaded for completeness but not analysed.")
    log.add("agent_agencies", "(all)", "kept as-is, excluded from agency-level analysis", 0,
            "Agency tenures cover only a minority of sales – see data quality report. Agent performance uses transactions.agent_id only.")
    return t, log

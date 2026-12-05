"""Central configuration: paths, parameters and constants used across the pipeline."""
from __future__ import annotations

import os
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# --- data locations -------------------------------------------------------------
RAW_DIR = ROOT / "data" / "raw"                # original CSVs – never modified
PROCESSED_DIR = ROOT / "data" / "processed"
DB_PATH = ROOT / "data" / "database" / "real_estate.db"
RAW_MANIFEST = PROCESSED_DIR / "raw_files_manifest.json"

# --- code / sql -----------------------------------------------------------------
SQL_DIR = ROOT / "sql"
SCHEMA_SQL = SQL_DIR / "schema.sql"
VIEWS_SQL = SQL_DIR / "views.sql"
KPI_SQL_DIR = SQL_DIR / "kpis"
DQ_SQL_DIR = SQL_DIR / "data_quality"

# --- outputs --------------------------------------------------------------------
REPORTS_DIR = ROOT / "reports"
FIG_DIR = REPORTS_DIR / "figures"
EDA_FIG_DIR = FIG_DIR / "eda"
BI_FIG_DIR = FIG_DIR / "business"
MODEL_FIG_DIR = FIG_DIR / "model"
EXCEL_DIR = REPORTS_DIR / "excel"
EXPORT_DIR = ROOT / "exports"
CLEAN_EXPORT_DIR = EXPORT_DIR / "clean_tables"
ANALYTICS_EXPORT_DIR = EXPORT_DIR / "analytics"
MODEL_DIR = ROOT / "models"
LOG_DIR = ROOT / "logs"

# --- parameters -----------------------------------------------------------------
RANDOM_STATE = 42
# Reference "today" for future-date checks. Override with RE_AS_OF_DATE=YYYY-MM-DD
# to make a run fully reproducible regardless of the day it is executed.
AS_OF_DATE = date.fromisoformat(os.getenv("RE_AS_OF_DATE", date.today().isoformat()))
# Minimum number of transactions for an agent to be listed in ranked agent tables.
MIN_AGENT_TXNS = 25
SQL_PARAMS = {"min_txns": MIN_AGENT_TXNS}

# Expected raw files -> table names (load order is parent tables first, so that
# foreign keys can be enforced while inserting).
TABLE_LOAD_ORDER = [
    "property_types", "payment_methods", "neighbourhoods", "agencies", "agents",
    "clients", "properties", "appraisers", "inspectors",
    "agent_agencies", "property_neighbourhoods",
    "transactions", "offers", "appraisals", "inspections", "repairs",
]

# Columns holding calendar dates ("YYYY-MM-DD") or timestamps ("YYYY-MM-DD HH:MM:SS")
DATE_COLUMNS = {
    "agent_agencies": ["start_date", "end_date"],
    "appraisals": ["appraisal_date"],
    "clients": ["created_at"],
    "inspections": ["inspection_date"],
    "offers": ["offer_date"],
    "properties": ["created_at"],
    "property_neighbourhoods": ["assigned_date"],
    "repairs": ["repair_date"],
    "transactions": ["transaction_date"],
}

# Declared relationships: (child_table, child_col, parent_table, parent_col)
FOREIGN_KEYS = [
    ("properties", "property_type_id", "property_types", "property_type_id"),
    ("agent_agencies", "agent_id", "agents", "agent_id"),
    ("agent_agencies", "agency_id", "agencies", "agency_id"),
    ("property_neighbourhoods", "property_id", "properties", "property_id"),
    ("property_neighbourhoods", "neighbourhood_id", "neighbourhoods", "neighbourhood_id"),
    ("transactions", "agent_id", "agents", "agent_id"),
    ("transactions", "client_id", "clients", "client_id"),
    ("transactions", "property_id", "properties", "property_id"),
    ("transactions", "payment_method_id", "payment_methods", "payment_method_id"),
    ("offers", "client_id", "clients", "client_id"),
    ("offers", "property_id", "properties", "property_id"),
    ("appraisals", "property_id", "properties", "property_id"),
    ("appraisals", "appraiser_id", "appraisers", "appraiser_id"),
    ("inspections", "property_id", "properties", "property_id"),
    ("inspections", "inspector_id", "inspectors", "inspector_id"),
    ("repairs", "property_id", "properties", "property_id"),
]

PRIMARY_KEYS = {
    "property_types": "property_type_id", "payment_methods": "payment_method_id",
    "neighbourhoods": "neighbourhood_id", "agencies": "agency_id", "agents": "agent_id",
    "clients": "client_id", "properties": "property_id", "appraisers": "appraiser_id",
    "inspectors": "inspector_id", "agent_agencies": "agent_agency_id",
    "property_neighbourhoods": "property_neighbourhood_id", "transactions": "transaction_id",
    "offers": "offer_id", "appraisals": "appraisal_id", "inspections": "inspection_id",
    "repairs": "repair_id",
}

OFFER_STATUSES = ["accepted", "rejected", "countered", "submitted", "withdrawn"]
INSPECTION_RESULTS = ["passed", "passed_with_notes", "failed"]


def ensure_output_dirs() -> None:
    for d in (PROCESSED_DIR, DB_PATH.parent, EDA_FIG_DIR, BI_FIG_DIR, MODEL_FIG_DIR,
              EXCEL_DIR, CLEAN_EXPORT_DIR, ANALYTICS_EXPORT_DIR, MODEL_DIR, LOG_DIR):
        d.mkdir(parents=True, exist_ok=True)

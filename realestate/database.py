"""Build the SQLite database from the cleaned tables."""
from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

import pandas as pd

from . import config

log = logging.getLogger(__name__)

# SQL column name -> DataFrame column name differences for the metadata tables
_META_RENAMES = {
    "data_quality_issues": {"check": "check_name", "table": "table_name", "column": "column_name"},
    "cleaning_log": {"table": "table_name", "column": "column_name"},
}


def connect(db_path: Path = config.DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _serialise(df: pd.DataFrame) -> pd.DataFrame:
    """Dates -> ISO text, booleans -> 0/1, so SQLite stores portable, sortable values."""
    out = df.copy()
    for col in out.columns:
        s = out[col]
        if pd.api.types.is_datetime64_any_dtype(s):
            has_time = (s.dropna().dt.hour.ne(0) | s.dropna().dt.minute.ne(0) | s.dropna().dt.second.ne(0)).any()
            out[col] = s.dt.strftime("%Y-%m-%d %H:%M:%S" if has_time else "%Y-%m-%d").astype(object).where(s.notna(), None)
        elif pd.api.types.is_bool_dtype(s):
            out[col] = s.astype(int)
        elif pd.api.types.is_string_dtype(s):
            out[col] = s.astype(object).where(s.notna(), None)
    return out


def build_database(clean: dict[str, pd.DataFrame], quality_issues: pd.DataFrame,
                   reliability: pd.DataFrame, cleaning_log: pd.DataFrame,
                   db_path: Path = config.DB_PATH, schema_sql: Path = config.SCHEMA_SQL,
                   views_sql: Path = config.VIEWS_SQL) -> Path:
    """Create a fresh database (any previous file is replaced) and load all tables."""
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()
    conn = connect(db_path)
    try:
        conn.executescript(Path(schema_sql).read_text())
        for name in config.TABLE_LOAD_ORDER:                       # parents before children
            _serialise(clean[name]).to_sql(name, conn, if_exists="append", index=False)
            log.info("Loaded %-26s %8d rows", name, len(clean[name]))
        for name, df in (("data_quality_issues", quality_issues),
                         ("relationship_reliability", reliability),
                         ("cleaning_log", cleaning_log)):
            df.rename(columns=_META_RENAMES.get(name, {})).to_sql(name, conn, if_exists="append", index=False)
        conn.executescript(Path(views_sql).read_text())
        conn.commit()

        # integrity verification -------------------------------------------------
        bad_fk = conn.execute("PRAGMA foreign_key_check").fetchall()
        if bad_fk:
            raise RuntimeError(f"Foreign key violations after load: {bad_fk[:5]}")
        res = conn.execute("PRAGMA integrity_check").fetchone()[0]
        if res != "ok":
            raise RuntimeError(f"SQLite integrity check failed: {res}")
        conn.execute("ANALYZE")
        conn.commit()
    finally:
        conn.close()
    return db_path


def table_counts(db_path: Path = config.DB_PATH) -> pd.DataFrame:
    with connect(db_path) as conn:
        names = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY 1")]
        return pd.DataFrame({"table": names, "rows": [conn.execute(f'SELECT COUNT(*) FROM "{n}"').fetchone()[0] for n in names]})

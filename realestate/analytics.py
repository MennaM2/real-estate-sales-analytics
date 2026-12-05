"""Run the reusable SQL files and collect their results as DataFrames."""
from __future__ import annotations

import logging
import re
import sqlite3
from pathlib import Path

import pandas as pd

from . import config, database

log = logging.getLogger(__name__)


def run_sql_file(conn: sqlite3.Connection, path: Path, params: dict | None = None) -> pd.DataFrame:
    """Execute one .sql file (exactly one statement) and return the result as a DataFrame."""
    sql = Path(path).read_text()
    return pd.read_sql_query(sql, conn, params=params or {})


def run_sql_folder(conn: sqlite3.Connection, folder: Path, params: dict | None = None) -> dict[str, pd.DataFrame]:
    """Run every *.sql file of a folder (sorted). Keys are the file stems without numeric prefix."""
    out = {}
    for path in sorted(Path(folder).glob("*.sql")):
        key = re.sub(r"^(dq_)?\d+_", "", path.stem)
        out[key] = run_sql_file(conn, path, params)
        log.info("SQL %-45s -> %d rows", path.name, len(out[key]))
    return out


def run_all(db_path: Path = config.DB_PATH) -> tuple[dict[str, pd.DataFrame], dict[str, pd.DataFrame]]:
    """Return (kpi_results, data_quality_results)."""
    with database.connect(db_path) as conn:
        kpis = run_sql_folder(conn, config.KPI_SQL_DIR, config.SQL_PARAMS)
        dq = run_sql_folder(conn, config.DQ_SQL_DIR, config.SQL_PARAMS)
    return kpis, dq


def export_results(results: dict[str, pd.DataFrame], out_dir: Path = config.ANALYTICS_EXPORT_DIR, prefix: str = "") -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, df in results.items():
        p = out_dir / f"{prefix}{name}.csv"
        df.to_csv(p, index=False)
        paths.append(p)
    return paths

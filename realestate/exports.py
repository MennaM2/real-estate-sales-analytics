"""CSV exports of the cleaned data and enriched analytical tables."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from . import config, database


def export_clean_tables(clean: dict[str, pd.DataFrame], out_dir: Path = config.CLEAN_EXPORT_DIR) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, df in clean.items():
        p = out_dir / f"{name}.csv"
        database._serialise(df).to_csv(p, index=False)
        paths.append(p)
    return paths


def export_enriched(db_path: Path = config.DB_PATH, out_dir: Path = config.CLEAN_EXPORT_DIR) -> list[Path]:
    """Flat, analysis-ready files built from the database views (one row per sale / offer / property / agent)."""
    paths = []
    with database.connect(db_path) as conn:
        for fname, view in (("enriched_transactions.csv", "v_transactions_enriched"), ("enriched_offers.csv", "v_offers_enriched"),
                            ("property_activity.csv", "v_property_activity"), ("agent_activity.csv", "v_agent_activity")):
            p = out_dir / fname
            pd.read_sql_query(f"SELECT * FROM {view}", conn).to_csv(p, index=False)
            paths.append(p)
    return paths

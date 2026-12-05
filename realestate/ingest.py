"""Load the raw CSV files (read-only) and profile them."""
from __future__ import annotations

import hashlib
import json
import logging
import zipfile
from pathlib import Path

import pandas as pd

from . import config

log = logging.getLogger(__name__)


def ensure_raw_data(zip_path: str | Path | None = None, raw_dir: Path = config.RAW_DIR) -> None:
    """Make sure the raw CSVs exist in ``raw_dir``; extract them from ``zip_path`` if given.

    Existing files are never overwritten, so the originals stay untouched.
    """
    raw_dir.mkdir(parents=True, exist_ok=True)
    missing = [t for t in config.TABLE_LOAD_ORDER if not (raw_dir / f"{t}.csv").exists()]
    if not missing:
        return
    if zip_path is None:
        raise FileNotFoundError(
            f"Missing raw files {missing} in {raw_dir}. Copy the dataset CSVs there or "
            f"run with --zip <path-to-dataset.zip>."
        )
    with zipfile.ZipFile(zip_path) as zf:
        for name in zf.namelist():
            if name.endswith(".csv") and not (raw_dir / Path(name).name).exists():
                (raw_dir / Path(name).name).write_bytes(zf.read(name))
                log.info("Extracted %s", name)


def checksum_raw(raw_dir: Path = config.RAW_DIR) -> dict[str, str]:
    """SHA-256 of each raw CSV – used to prove the originals are preserved."""
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(raw_dir.glob("*.csv"))}


def write_manifest(checksums: dict[str, str], path: Path = config.RAW_MANIFEST) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(checksums, indent=2))


def verify_manifest(path: Path = config.RAW_MANIFEST, raw_dir: Path = config.RAW_DIR) -> bool:
    return json.loads(path.read_text()) == checksum_raw(raw_dir)


def load_raw_tables(raw_dir: Path = config.RAW_DIR) -> dict[str, pd.DataFrame]:
    """Read every expected CSV exactly as stored (zip codes as text, nothing else coerced)."""
    tables: dict[str, pd.DataFrame] = {}
    for name in config.TABLE_LOAD_ORDER:
        path = raw_dir / f"{name}.csv"
        if not path.exists():
            raise FileNotFoundError(path)
        dtype = {"zip_code": "string"} if name in ("agencies", "properties") else None
        tables[name] = pd.read_csv(path, dtype=dtype)
    extra = {p.stem for p in raw_dir.glob("*.csv")} - set(tables)
    if extra:
        log.warning("Raw files not part of the expected schema (ignored): %s", sorted(extra))
    return tables


def profile_tables(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """One row per column: dtype, nulls, distinct values – the structural inventory."""
    rows = []
    for tname, df in tables.items():
        for col in df.columns:
            s = df[col]
            rows.append({
                "table": tname, "column": col, "dtype": str(s.dtype), "rows": len(df),
                "null_count": int(s.isna().sum()), "null_pct": round(100 * s.isna().mean(), 2),
                "distinct": int(s.nunique(dropna=True)),
                "is_primary_key": col == config.PRIMARY_KEYS.get(tname),
            })
    return pd.DataFrame(rows)

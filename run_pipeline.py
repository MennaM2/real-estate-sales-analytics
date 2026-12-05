#!/usr/bin/env python3
"""End-to-end pipeline: raw CSVs -> quality checks -> cleaning -> SQLite -> SQL KPIs -> charts -> model -> reports.

Usage:
    python run_pipeline.py                      # full run
    python run_pipeline.py --skip-ml            # without the machine-learning experiment
    python run_pipeline.py --zip dataset.zip    # extract the CSVs from the dataset archive first (if data/raw is empty)
"""
from __future__ import annotations

import argparse
import logging
import sys
import time

from realestate import (analytics, bi_charts, cleaning, config, database, eda, excel_report, exports, ingest,
                        ml, quality, reports)

log = logging.getLogger("pipeline")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--zip", help="dataset .zip to extract into data/raw when the CSVs are missing")
    ap.add_argument("--skip-ml", action="store_true", help="skip the offer-acceptance experiment")
    ap.add_argument("--permutations", type=int, default=50, help="label permutations for the model significance test")
    args = ap.parse_args(argv)

    config.ensure_output_dirs()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(message)s", datefmt="%H:%M:%S",
                        handlers=[logging.StreamHandler(sys.stdout), logging.FileHandler(config.LOG_DIR / "pipeline.log", mode="w")])
    logging.getLogger("matplotlib").setLevel(logging.WARNING)
    t0 = time.time()

    def step(msg):
        log.info("=" * 8 + " %s", msg)

    step("1/9 Raw data: locate, checksum")
    ingest.ensure_raw_data(args.zip)
    checksums = ingest.checksum_raw(); ingest.write_manifest(checksums)

    step("2/9 Load and profile raw tables")
    raw = ingest.load_raw_tables()
    profile = ingest.profile_tables(raw)
    config.ANALYTICS_EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    profile.to_csv(config.ANALYTICS_EXPORT_DIR / "column_profile.csv", index=False)

    step("3/9 Data-quality checks (on raw data)")
    issues = quality.run_issue_checks(raw); reliability = quality.run_reliability_checks(raw)
    issues.to_csv(config.ANALYTICS_EXPORT_DIR / "data_quality_issues.csv", index=False)
    reliability.to_csv(config.ANALYTICS_EXPORT_DIR / "relationship_reliability.csv", index=False)
    log.info("%d checks, %d with findings", len(issues), int((issues.severity != "ok").sum()))

    step("4/9 Cleaning + clean CSV exports")
    clean, clog = cleaning.clean_tables(raw)
    log_df = clog.to_frame(); log_df.to_csv(config.ANALYTICS_EXPORT_DIR / "cleaning_log.csv", index=False)
    exports.export_clean_tables(clean)

    step("5/9 SQLite database")
    database.build_database(clean, issues, reliability, log_df)
    exports.export_enriched()
    log.info("\n%s", database.table_counts().to_string(index=False))

    step("6/9 SQL KPIs and analytics")
    kpis, dq = analytics.run_all()
    analytics.export_results(kpis); analytics.export_results(dq, prefix="")

    step("7/9 Charts")
    eda.run_all(issues); bi_charts.run_all(kpis)

    ml_res = None
    if not args.skip_ml:
        step("8/9 Machine-learning experiment")
        ml_res = ml.run_experiment(n_permutations=args.permutations)
        ml.make_figures(ml_res); ml.save_model(ml_res)
        ml_res["cv"].to_csv(config.ANALYTICS_EXPORT_DIR / "model_cv_results.csv", index=False)
        ml_res["test"].to_csv(config.ANALYTICS_EXPORT_DIR / "model_test_results.csv", index=False)
        ml_res["univariate"].to_csv(config.ANALYTICS_EXPORT_DIR / "model_univariate_screen.csv", index=False)
        log.info("Model verdict: %s", ml_res["verdict"])
    else:
        step("8/9 Machine-learning experiment skipped")

    step("9/9 Reports and Excel workbook")
    reports.data_quality_report(profile, issues, reliability, kpis, dq, raw)
    reports.cleaning_log_report(log_df)
    reports.business_insights_report(kpis, ml_res=ml_res)
    if ml_res:
        reports.model_evaluation_report(ml_res)
    xlsx = excel_report.build_workbook(kpis, dq, issues, reliability, log_df, ml_res)
    log.info("Excel: %s", xlsx)

    if not ingest.verify_manifest():
        log.error("RAW FILES CHANGED DURING THE RUN"); return 1
    log.info("Raw files verified unchanged (SHA-256).")
    log.info("Done in %.0fs", time.time() - t0)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

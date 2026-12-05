import sqlite3

import pytest

from realestate import database


def test_tables_views_indexes_exist(tiny_db):
    with database.connect(tiny_db) as c:
        names = {r[0] for r in c.execute("SELECT name FROM sqlite_master")}
    assert {"transactions", "offers", "properties", "v_transactions_enriched", "v_offers_enriched",
            "idx_txn_property", "idx_offers_status", "data_quality_issues", "cleaning_log"} <= names


def test_row_counts_and_iso_dates(tiny_db):
    with database.connect(tiny_db) as c:
        assert c.execute("SELECT COUNT(*) FROM transactions").fetchone()[0] == 6
        assert c.execute("SELECT transaction_date FROM transactions WHERE transaction_id=1").fetchone()[0] == "2021-03-01"
        assert c.execute("SELECT created_at FROM clients WHERE client_id=1").fetchone()[0] == "2021-01-01 10:00:00"
        assert c.execute("SELECT zip_code FROM properties WHERE property_id=1").fetchone()[0] == "02139"      # leading zero kept
        assert c.execute("SELECT end_date FROM agent_agencies").fetchone()[0] is None


def test_foreign_keys_are_enforced(tiny_db):
    with database.connect(tiny_db) as c:
        with pytest.raises(sqlite3.IntegrityError):
            c.execute("INSERT INTO transactions VALUES (99, 999, 1, 1, 1, 100.0, '2021-01-01', 0, 0)")


def test_check_constraints_are_enforced(tiny_db):
    with database.connect(tiny_db) as c:
        with pytest.raises(sqlite3.IntegrityError):
            c.execute("INSERT INTO offers VALUES (99, 1, 1, 100.0, '2021-01-01', 'maybe', 0)")
        with pytest.raises(sqlite3.IntegrityError):
            c.execute("INSERT INTO transactions VALUES (98, 1, 1, 1, 1, -1.0, '2021-01-01', 0, 0)")


def test_rebuild_replaces_existing_db(tmp_path, raw):
    from realestate import cleaning, quality
    clean, log = cleaning.clean_tables(raw, as_of="2026-01-01")
    args = (clean, quality.run_issue_checks(raw, "2026-01-01"), quality.run_reliability_checks(raw), log.to_frame())
    p = tmp_path / "x.db"
    database.build_database(*args, db_path=p); database.build_database(*args, db_path=p)
    with database.connect(p) as c:
        assert c.execute("SELECT COUNT(*) FROM transactions").fetchone()[0] == 6

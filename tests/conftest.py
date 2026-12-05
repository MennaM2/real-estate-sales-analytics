"""Shared fixtures.

NOTE: the tiny tables below exist ONLY to unit-test the code against hand-computed answers.
They are never used by the pipeline, reports or exports.
"""
from __future__ import annotations

import pandas as pd
import pytest

from realestate import analytics, cleaning, database, quality


def tiny_raw() -> dict[str, pd.DataFrame]:
    d = pd.DataFrame
    return {
        "property_types": d({"property_type_id": [1, 2], "type_name": ["condo", "duplex"]}),
        "payment_methods": d({"payment_method_id": [1, 2], "method_name": ["cash", "va_loan"]}),
        "neighbourhoods": d({"neighbourhood_id": [1], "city": ["Boston"], "name": ["Back Bay"], "state": ["MA"]}),
        "agencies": d({"agency_id": [1], "address": ["1 Main St"], "agency_name": ["A Inc"], "city": ["Boston"], "phone": ["(617) 000-0000"], "state": ["MA"], "zip_code": ["02139"]}),
        "agents": d({"agent_id": [1, 2, 3], "email": ["a@x.com", "b@x.com", "c@x.com"], "first_name": ["A", "B", "C"], "last_name": ["One", "Two", "Three"],
                     "license_number": ["RE-1", "RE-2", "RE-3"], "phone": ["(1) 1", "(2) 2", "(3) 3"]}),
        "clients": d({"client_id": [1, 2, 3], "created_at": ["2021-01-01 10:00:00", "2021-06-01 10:00:00", "2022-01-01 10:00:00"],
                      "email": ["dup@x.com", "dup@x.com", "z@x.com"], "first_name": ["C1", "C2", "C3"], "last_name": ["L", "L", "L"], "phone": ["(1) 1", "(2) 2", "(3) 3"]}),
        "properties": d({"property_id": [1, 2, 3], "address": ["a", "b", "c"], "city": ["Boston", "Boston", "Austin"], "created_at": ["2021-01-01 09:00:00"] * 3,
                         "price": [500000.0, 250000.0, 750000.0], "property_type_id": [1, 1, 2], "state": ["MA", "MA", "TX"], "zip_code": ["02139", "02140", "73301"]}),
        "appraisers": d({"appraiser_id": [1], "first_name": ["P"], "last_name": ["Q"], "license_number": ["APR-1"]}),
        "inspectors": d({"inspector_id": [1], "first_name": ["P"], "last_name": ["Q"], "license_number": ["INS-1"]}),
        "agent_agencies": d({"agent_agency_id": [1], "agency_id": [1], "agent_id": [1], "end_date": [None], "start_date": ["2021-01-01"]}),
        "property_neighbourhoods": d({"property_neighbourhood_id": [1], "assigned_date": ["2023-01-01"], "neighbourhood_id": [1], "property_id": [1]}),
        # six sales: prices 100k..600k, total 2.1M, median 350k; rows 1 and 2 = same property same day
        "transactions": d({"transaction_id": [1, 2, 3, 4, 5, 6], "agent_id": [1, 1, 2, 2, 3, 1], "client_id": [1, 2, 3, 3, 1, 2],
                           "payment_method_id": [1, 1, 2, 2, 1, 2], "property_id": [1, 1, 2, 3, 3, 2],
                           "sale_price": [100000.0, 200000.0, 300000.0, 400000.0, 500000.0, 600000.0],
                           "transaction_date": ["2021-03-01", "2021-03-01", "2021-07-10", "2022-02-01", "2022-05-05", "2022-12-31"]}),
        # offers: 2 accepted, 2 rejected, 1 countered, 1 submitted
        "offers": d({"offer_id": [1, 2, 3, 4, 5, 6], "client_id": [1, 1, 2, 3, 3, 2], "offer_amount": [400000.0, 450000.0, 240000.0, 700000.0, 710000.0, 500000.0],
                     "offer_date": ["2021-02-01", "2021-03-01", "2021-03-02", "2021-04-01", "2021-04-01", "2021-05-01"],
                     "property_id": [1, 1, 2, 3, 3, 1],
                     "status": ["rejected", "accepted", "accepted", "rejected", "countered", "submitted"]}),
        "appraisals": d({"appraisal_id": [1], "appraisal_date": ["2021-02-15"], "appraised_value": [480000.0], "appraiser_id": [1], "property_id": [1]}),
        "inspections": d({"inspection_id": [1, 2], "inspection_date": ["2021-02-01", "2021-03-01"], "inspector_id": [1, 1], "property_id": [1, 1], "result": ["failed", "passed"]}),
        "repairs": d({"repair_id": [1], "cost": [1000.0], "description": ["x"], "property_id": [1], "repair_date": ["2021-02-20"]}),
    }


@pytest.fixture()
def raw():
    return tiny_raw()


@pytest.fixture()
def tiny_db(tmp_path, raw):
    clean, log = cleaning.clean_tables(raw, as_of="2026-01-01")
    path = database.build_database(clean, quality.run_issue_checks(raw, "2026-01-01"), quality.run_reliability_checks(raw), log.to_frame(), db_path=tmp_path / "t.db")
    return path

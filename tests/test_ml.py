import numpy as np
import pandas as pd
import pytest

from realestate import ml


def test_prior_count_is_strictly_earlier():
    df = pd.DataFrame({"client_id": [1, 1, 1, 2], "offer_date": pd.to_datetime(["2021-01-01", "2021-01-05", "2021-01-05", "2021-01-01"])})
    # same-day offers do not count each other; only strictly earlier ones do
    assert ml._prior_count(df, "client_id").tolist() == [0, 1, 1, 0]


def test_target_frame_keeps_only_final_decisions_in_time_order(tiny_db):
    full = ml.build_offer_dataset(tiny_db)
    d = ml.make_target_frame(full)
    assert set(d.status) == {"accepted", "rejected"} and len(d) == 4
    assert d.offer_date.is_monotonic_increasing and set(d.accepted) == {0, 1}


def test_chronological_split_has_no_overlap_or_time_leak():
    d = pd.DataFrame({"offer_date": pd.date_range("2021-01-01", periods=100), "offer_id": range(100)})
    tr, te = ml.chronological_split(d, 0.2)
    assert len(tr) == 80 and len(te) == 20 and tr.offer_date.max() < te.offer_date.min()
    assert set(tr.offer_id).isdisjoint(te.offer_id)


def test_history_features_use_only_earlier_records(tiny_db):
    f = ml.build_offer_dataset(tiny_db).set_index("offer_id")
    # property 1 inspections: failed 2021-02-01, passed 2021-03-01
    assert f.loc[1, "latest_inspection_result"] == "none_before_offer"          # offer 1 on 2021-02-01: same-day inspection must NOT be used
    assert f.loc[2, "latest_inspection_result"] == "failed"                      # offer 2 on 2021-03-01: passed (same day) not used, failed (earlier) used
    assert f.loc[6, "latest_inspection_result"] == "passed"                      # offer 6 on 2021-05-01
    assert np.isnan(f.loc[1, "latest_appraisal_to_offer_ratio"])                 # appraisal 2021-02-15 is after offer 1
    assert f.loc[2, "latest_appraisal_to_offer_ratio"] == pytest.approx(480000 / 450000)
    assert f.loc[1, "log_prior_repair_cost"] == 0 and f.loc[2, "log_prior_repair_cost"] == pytest.approx(np.log1p(1000))
    assert f.loc[2, "client_prior_offers"] == 1 and f.loc[1, "client_prior_offers"] == 0
    assert f.loc[6, "property_prior_offers"] == 2                                # offers 1 and 2 precede offer 6 on property 1


def test_no_outcome_or_identifier_features():
    banned = {"status", "accepted", "offer_id", "client_id", "property_id", "offer_amount"}
    assert banned.isdisjoint(ml.FEATURES)
    assert not any(f.startswith("flag_") for f in ml.FEATURES)


def test_wilson_and_bootstrap_helpers():
    from realestate.plotting import wilson_ci
    lo, hi = wilson_ci(50, 100)
    assert lo < 0.5 < hi and 0 < lo and hi < 1
    rng = np.random.default_rng(0); y = rng.integers(0, 2, 500)
    lo, hi = ml.bootstrap_auc_ci(y, rng.random(500), n_boot=200)
    assert lo < 0.5 < hi                                                        # random scores -> CI covers 0.5
    lo, hi = ml.bootstrap_auc_ci(y, y + rng.normal(0, .1, 500), n_boot=200)
    assert lo > 0.9                                                             # informative scores -> clearly above chance


def test_pipeline_runs_inside_cv_without_leakage_on_signal_data():
    """Sanity check of the modelling code: on data WITH a planted signal the pipeline must find it, proving that a null result on the real data is not a bug."""
    from sklearn.model_selection import cross_val_score, StratifiedKFold
    rng = np.random.default_rng(1); n = 600
    X = pd.DataFrame({c: rng.normal(size=n) for c in ml.NUMERIC})
    for c in ml.CATEGORICAL: X[c] = rng.choice(["a", "b", "c"], n)
    y = (X["log_offer_amount"] + rng.normal(0, .5, n) > 0).astype(int)          # planted signal
    pipe = ml.candidate_models()["Logistic regression"]
    auc = cross_val_score(pipe, X[ml.FEATURES], y, cv=StratifiedKFold(5, shuffle=True, random_state=0), scoring="roc_auc").mean()
    assert auc > 0.85

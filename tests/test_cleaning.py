import copy

import pandas as pd

from realestate import cleaning
from .conftest import tiny_raw


def test_normalize_zip_preserves_and_pads():
    s = pd.Series(["02139", "2139", " 73301 ", "ABCDE", None], dtype="string")
    out = cleaning.normalize_zip(s)
    assert out.tolist()[:4] == ["02139", "02139", "73301", "ABCDE"]     # padded, trimmed, non-numeric untouched
    assert pd.isna(out.iloc[4])


def test_strip_text_collapses_whitespace():
    out = cleaning.strip_text(pd.Series(["  a  b ", "c", None]))
    assert out.tolist()[:2] == ["a b", "c"] and pd.isna(out.iloc[2])


def test_parse_dates_never_guesses():
    out = cleaning.parse_dates(pd.Series(["2021-03-01", "not a date", None]))
    assert out.iloc[0] == pd.Timestamp("2021-03-01") and out.iloc[1:].isna().all()


def test_clean_tables_drops_nothing_and_leaves_raw_untouched():
    raw = tiny_raw(); before = copy.deepcopy(raw)
    clean, log = cleaning.clean_tables(raw, as_of="2026-01-01")
    for name in raw:
        assert len(clean[name]) == len(raw[name])
        pd.testing.assert_frame_equal(raw[name], before[name])           # inputs not mutated
    assert (log.to_frame().rows_affected >= 0).all()


def test_flags_are_correct():
    clean, _ = cleaning.clean_tables(tiny_raw(), as_of="2026-01-01")
    t = clean["transactions"].set_index("transaction_id")
    assert t.loc[[1, 2], "flag_same_day_property_sale"].all() and not t.loc[3:, "flag_same_day_property_sale"].any()
    # client 3 was created 2022-01-01 -> sale 3 (2021-07-10) is before creation
    assert bool(t.loc[3, "flag_sale_before_client_created"]) and not bool(t.loc[4, "flag_sale_before_client_created"])
    assert clean["clients"].flag_duplicate_email.tolist() == [True, True, False]
    o = clean["offers"].set_index("offer_id")
    assert bool(o.loc[3, "flag_offer_before_client_created"])          # client 2 created 2021-06-01, offer dated 2021-03-02
    assert not bool(o.loc[1, "flag_offer_before_client_created"])      # client 1 created 2021-01-01, offer dated 2021-02-01

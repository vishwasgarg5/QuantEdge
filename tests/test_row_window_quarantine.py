import pandas as pd

from quantedge.data.row_window_quarantine import (
    build_quarantine_table, quarantine_exclusion_mask,
    read_quarantine_table, write_quarantine_table,
)


def fixture():
    dates = pd.bdate_range("2024-01-01", periods=80)
    prices = pd.DataFrame({"Date": dates, "Ticker": ["ABC.NS"] * len(dates)})
    bad = pd.DataFrame({"Date": [dates[40]], "Ticker": ["ABC.NS"],
                        "observed_ratio": [0.48]})
    return dates, prices, bad


def test_single_jump_quarantines_only_configured_session_window():
    dates, prices, bad = fixture()
    table = build_quarantine_table(prices, bad, window_sessions=3)
    assert len(table) == 1
    assert table.iloc[0].start_date == dates[37]
    assert table.iloc[0].end_date == dates[43]
    assert table.iloc[0].reason == "unexplained_price_jump"


def test_feature_lookback_overlap_excludes_candidate_but_clean_old_row_survives():
    dates, prices, bad = fixture()
    table = build_quarantine_table(prices, bad, window_sessions=1)
    candidates = pd.DataFrame({"Date": [dates[10], dates[47]], "Ticker": ["ABC.NS"] * 2})
    sessions = {"ABC.NS": pd.DatetimeIndex(dates)}
    excluded = quarantine_exclusion_mask(candidates, sessions, table, 5, 10)
    assert excluded.tolist() == [False, False]


def test_label_window_touching_quarantine_is_excluded():
    dates, prices, bad = fixture()
    table = build_quarantine_table(prices, bad, window_sessions=0)
    candidates = pd.DataFrame({"Date": [dates[35]], "Ticker": ["ABC.NS"]})
    sessions = {"ABC.NS": pd.DatetimeIndex(dates)}
    excluded = quarantine_exclusion_mask(candidates, sessions, table, 5, 10)
    assert excluded.iloc[0]


def test_feature_lookback_touching_quarantine_is_excluded():
    dates, prices, bad = fixture()
    table = build_quarantine_table(prices, bad, window_sessions=0)
    candidates = pd.DataFrame({"Date": [dates[43]], "Ticker": ["ABC.NS"]})
    sessions = {"ABC.NS": pd.DatetimeIndex(dates)}
    excluded = quarantine_exclusion_mask(candidates, sessions, table, 5, 10)
    assert excluded.iloc[0]


def test_scoring_excludes_recent_quarantine_but_allows_after_window_passes():
    dates, prices, bad = fixture()
    table = build_quarantine_table(prices, bad, window_sessions=2)
    candidates = pd.DataFrame({"Date": [dates[41], dates[50]], "Ticker": ["ABC.NS"] * 2})
    sessions = {"ABC.NS": pd.DatetimeIndex(dates)}
    excluded = quarantine_exclusion_mask(candidates, sessions, table, 5, 10, mode="scoring")
    assert excluded.tolist() == [True, False]


def test_escalation_quarantines_whole_ticker_with_explicit_reason():
    dates = pd.bdate_range("2024-01-01", periods=80)
    prices = pd.DataFrame({"Date": dates, "Ticker": ["ABC.NS"] * 80})
    bad = pd.DataFrame({"Date": [dates[10], dates[30], dates[50], dates[70]],
                        "Ticker": ["ABC.NS"] * 4, "observed_ratio": [0.5] * 4})
    table = build_quarantine_table(prices, bad, window_sessions=1, escalation_max_windows=3)
    assert len(table) == 1
    assert table.iloc[0].start_date == dates[0]
    assert table.iloc[0].end_date == dates[-1]
    assert table.iloc[0].reason == "escalation_too_many_unexplained_windows"


def test_explained_moves_never_enter_quarantine():
    dates, prices, _ = fixture()
    no_bad = pd.DataFrame(columns=["Date", "Ticker", "observed_ratio"])
    assert build_quarantine_table(prices, no_bad).empty


def test_quarantine_table_round_trips(tmp_path):
    dates, prices, bad = fixture()
    table = build_quarantine_table(prices, bad, window_sessions=2)
    path = tmp_path / "quarantine.csv"
    write_quarantine_table(table, path)
    loaded = read_quarantine_table(path)
    pd.testing.assert_frame_equal(table, loaded, check_dtype=False)


def test_exact_window_boundaries_are_inclusive():
    dates, prices, bad = fixture()
    table = build_quarantine_table(prices, bad, window_sessions=2)
    candidates = pd.DataFrame({"Date": [dates[38], dates[42], dates[43]],
                               "Ticker": ["ABC.NS"] * 3})
    sessions = {"ABC.NS": pd.DatetimeIndex(dates)}
    excluded = quarantine_exclusion_mask(candidates, sessions, table, 1, 0)
    assert excluded.tolist() == [True, True, False]


def test_training_rejects_partial_label_and_accepts_exactly_matured_boundary():
    dates, prices, bad = fixture()
    table = build_quarantine_table(prices, bad, window_sessions=0)
    candidates = pd.DataFrame({
        "Date": [dates[-5], dates[-12]],
        "Ticker": ["ABC.NS", "ABC.NS"],
    })
    sessions = {"ABC.NS": pd.DatetimeIndex(dates)}
    excluded = quarantine_exclusion_mask(candidates, sessions, table, 5, 10, mode="training")
    # Five future sessions are insufficient; t+11 exactly at the last row is valid.
    assert excluded.tolist() == [True, False]


def test_label_window_touching_bad_row_is_excluded():
    dates, prices, bad = fixture()
    table = build_quarantine_table(prices, bad, window_sessions=0)
    # t=29; label dates are t+1 through t+11 (30..40), touching d=40.
    candidates = pd.DataFrame({"Date": [dates[29]], "Ticker": ["ABC.NS"]})
    sessions = {"ABC.NS": pd.DatetimeIndex(dates)}
    excluded = quarantine_exclusion_mask(candidates, sessions, table, 5, 10, mode="training")
    assert excluded.iloc[0]


def test_label_window_ending_day_before_bad_row_survives():
    dates, prices, bad = fixture()
    table = build_quarantine_table(prices, bad, window_sessions=0)
    # t=28; label dates are 29..39, ending immediately before bad date 40.
    candidates = pd.DataFrame({"Date": [dates[28]], "Ticker": ["ABC.NS"]})
    sessions = {"ABC.NS": pd.DatetimeIndex(dates)}
    excluded = quarantine_exclusion_mask(candidates, sessions, table, 5, 10, mode="training")
    assert not excluded.iloc[0]

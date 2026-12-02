import pandas as pd

from quantedge.data.clean_price_data import clean_price_data


def test_fills_only_short_price_gaps_and_never_volume_or_backfills():
    calendar = pd.date_range("2024-01-01", periods=7, freq="B")
    frame = pd.DataFrame({
        "Date": [calendar[0], calendar[4], calendar[5], calendar[6]],
        "Ticker": ["ABC.NS"] * 4,
        "Open": [10, 14, 15, 16], "High": [11, 15, 16, 17],
        "Low": [9, 13, 14, 15], "Close": [10, 14, 15, 16],
        "Adj Close": [10, 14, 15, 16], "Volume": [100, 100, 100, 100],
    })
    cleaned, report = clean_price_data(frame, calendar, max_fill_days=3)
    assert cleaned.loc[1, "Close"] == 10
    assert cleaned.loc[2, "Close"] == 10
    assert cleaned.loc[3, "Close"] == 10
    assert cleaned.loc[1:3, "Volume"].isna().all()
    assert cleaned.loc[1:3, "is_filled"].all()
    assert not cleaned.loc[0, "is_filled"]
    assert report["filled_price_rows"] == 3


def test_invalid_ohlc_is_flagged_and_removed_from_prices():
    calendar = pd.date_range("2024-01-01", periods=1)
    frame = pd.DataFrame({"Date": calendar, "Ticker": ["ABC.NS"], "Open": [10],
                          "High": [8], "Low": [9], "Close": [9.5], "Volume": [1]})
    cleaned, report = clean_price_data(frame, calendar)
    assert cleaned.iloc[0]["invalid_ohlc"]
    assert pd.isna(cleaned.iloc[0]["Close"])
    assert report["invalid_ohlc_rows"] == 1


def test_filled_rows_are_auditable_and_never_label_endpoints():
    from quantedge.labels.build_forward_labels import build_forward_labels
    calendar=pd.bdate_range("2024-01-01",periods=5)
    prices=pd.DataFrame({"Date":calendar,"Ticker":"AAA.NS","Open":[10]*5,"Close":[10,10,11,12,13],
                         "is_filled":[False,False,True,False,False]})
    labels=build_forward_labels(prices,{"labels":{"horizon_trading_days":1,"target_return_pct":5}},drop_unlabeled=False)
    assert pd.isna(labels.loc[1,"label"])
    assert pd.isna(labels.loc[2,"label"])

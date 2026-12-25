"""Synthetic fixtures exclusively for local verification."""

import numpy as np
import pandas as pd
import pytest
from forecasting.anomalies import detect
from forecasting.charts import render
from forecasting.data import market_history, weekly_sales
from forecasting.evaluation import score, splits
from forecasting.market import forecast_market
from forecasting.sales import forecast_sales, predict


@pytest.fixture
def sales():
    dates = pd.date_range("2014-01-12", periods=207, freq="W-SUN", name="week_end")
    return pd.Series(
        np.random.default_rng(43).normal(10000, 2000, len(dates)), index=dates
    )


def test_metrics():
    assert score([1, 3], [3, 1]) == dict(mae=2, rmse=2, bias=0, wape_pct=100)
    assert score([0], [1])["wape_pct"] is None


def test_no_overlap():
    windows = list(splits(207, 4, 1))
    for prev, nxt in zip(windows, windows[1:]):
        assert prev[2].stop <= nxt[1]
    assert windows[-1][2].stop == 207


def test_baselines(sales):
    assert np.allclose(predict(sales, "Seasonal 52", 4)[0], sales.iloc[-52:-48])
    assert np.allclose(predict(sales, "Last value", 4)[0], sales.iloc[-1])


def test_weekly(tmp_path):
    path = tmp_path / "sales.csv"
    days = pd.date_range("2014-01-03", "2017-12-30")
    data = pd.DataFrame(dict(row_id=np.arange(len(days)), order_date=days, sales=1))
    data.to_csv(path, index=False)
    y = weekly_sales(path)
    assert len(y) == 207 and y.sum() == 207 * 7
    data.drop(index=range(100, 120)).to_csv(path, index=False)
    with pytest.raises(ValueError):
        weekly_sales(path)


@pytest.mark.parametrize(
    "body",
    [
        "",
        "a,b",
        "1,bad,5",
        "1,2014-01-01,X",
        "1,2014-01-01,1\n1,2014-01-02,1",
        "1,2014-01-01,1",
    ],
)
def test_bad_sales(tmp_path, body):
    path = tmp_path / "bad.csv"
    path.write_text("row_id,order_date,sales\n" + body)
    with pytest.raises(ValueError):
        weekly_sales(path)


def test_invalid_market(tmp_path):
    path = tmp_path / "snapshot.csv"
    path.write_text("Company,Industry\na,b")
    with pytest.raises(ValueError):
        market_history([path])


def test_sales_pipeline(sales, tmp_path):
    report = forecast_sales(sales, tmp_path)
    future = pd.read_csv(tmp_path / "future.csv")
    assert len(future) == 16 and future.selected.sum() == 4
    assert (future.lower90 <= future.upper90).all()
    assert report["first_week_end"] == "2018-01-07"
    detect(sales).to_csv(tmp_path / "anomalies.csv")
    render(tmp_path)
    assert (tmp_path / "review.html").is_file()
    sales.iloc[-4:] += 2000
    assert forecast_sales(sales, tmp_path)["selected"] == report["selected"]


def test_constant_and_spike(sales):
    sales[:] = 500
    assert (detect(sales).severity == "Normal").all()
    sales.iloc[-1] = 99999
    assert detect(sales).iloc[-1].severity != "Normal"


def test_causal(sales):
    old = detect(sales)
    sales.iloc[-3:] = 0
    pd.testing.assert_frame_equal(old.iloc[:-3], detect(sales).iloc[:-3])


def test_market_pipeline(tmp_path):
    path = tmp_path / "signal.csv"
    dates = pd.bdate_range("2022-01-03", periods=150)
    data = pd.DataFrame(
        {
            "Date": dates.strftime("%d-%b-%Y"),
            "Close": 100 + np.sin(np.arange(len(dates))),
        }
    )
    data.to_csv(path, index=False)
    history = market_history([path, path])
    assert len(history) == 150
    result = forecast_market(history, tmp_path)
    assert len(result["test"]) == 2
    future = pd.read_csv(tmp_path / "future.csv", parse_dates=["ds"])
    assert len(future) == 10 and future.ds.min() > dates[-1]
    assert (future.ds.dt.weekday < 5).all()
    render(tmp_path, True)
    data.loc[1, "Date"] = data.loc[0, "Date"]
    data.to_csv(path, index=False)
    with pytest.raises(ValueError):
        market_history([path])

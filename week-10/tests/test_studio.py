"""Contract checks and local UI navigation using generated pipeline exports."""

from pathlib import Path

import pytest
from forecasting.studio_data import (
    filter_alerts,
    forecast_slice,
    load_sales,
    market_status,
)
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "app/main.py"


def test_forecast_contract():
    d = load_sales()
    for model in d["future"].model.unique():
        f = forecast_slice(d, model, 4)
        assert len(f) == 4 and f.date.min() > d["history"].week_end.max()
        assert f.prediction.notna().all()
    with pytest.raises(ValueError):
        forecast_slice(d, "missing", 1)


def test_alert_filter():
    alerts = load_sales()["alerts"]
    assert len(filter_alerts(alerts, "All flagged")) == len(
        filter_alerts(alerts, "High")
    ) + len(filter_alerts(alerts, "Review"))


def check_app(at):
    assert not at.exception and not at.error
    assert at.get("plotly_chart") and at.get("download_button")


def test_controls():
    at = AppTest.from_file(str(APP), default_timeout=45).run()
    check_app(at)
    at.selectbox[0].select("Last value")
    at.selectbox[1].select(2)
    at.selectbox[2].select(52).run()
    check_app(at)
    expected = forecast_slice(load_sales(), "Last value", 2)
    assert at.metric[0].value == f"${expected.prediction.sum():,.0f}"
    assert len(at.dataframe[0].value) == 2


def test_pages():
    at = AppTest.from_file(str(APP), default_timeout=45).run()
    for name in ("Model comparison", "Sales patterns", "Anomaly review"):
        at.sidebar.radio[0].set_value(name).run()
        check_app(at)
    at.radio[-1 if at.radio[-1].label == "Show" else 0].set_value("High").run()
    assert not at.exception and not at.error
    at.sidebar.radio[0].set_value("NIFTY 50").run()
    assert not at.exception and not at.error
    if isinstance(market_status(), dict):
        check_app(at)
    else:
        assert at.info

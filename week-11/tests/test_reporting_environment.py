"""Check the local reporting toolchain without reading customer data."""

import io
from zipfile import ZipFile

import plotly.graph_objects as go
from pptx import Presentation


def test_offline_chart():
    chart = go.Figure(go.Bar(x=["Example"], y=[3]))
    html = chart.to_html(include_plotlyjs=True)
    assert "Plotly.newPlot" in html
    assert '<script src="https://cdn.plot.ly' not in html


def test_presentation_round_trip():
    deck = Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[0])
    slide.shapes.title.text = "MetricLoom BI"
    buffer = io.BytesIO()
    deck.save(buffer)
    with ZipFile(buffer) as archive:
        assert archive.testzip() is None
    assert Presentation(buffer).slides[0].shapes.title.text == "MetricLoom BI"

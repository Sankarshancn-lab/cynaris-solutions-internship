import csv
from decimal import Decimal as D

import pytest
from executive_reporting.charts import figure
from executive_reporting.metrics import FIELDS, measure, read_rows
from executive_reporting.narrative import story
from executive_reporting.pipeline import export, validate


def fixture_file(tmp_path, change=None):
    path = tmp_path / "example.csv"
    with path.open("w", encoding="utf-8", newline="") as f:
        out = csv.DictWriter(f, fieldnames=FIELDS)
        out.writeheader()
        for i in range(48):
            day = f"{2014 + i // 12}-{i % 12 + 1:02}-01"
            r = dict.fromkeys(FIELDS, "Example")
            r.update(
                row_id=str(i),
                order_id=str(i // 2),
                order_date=day,
                ship_date=day,
                customer_id=str(i % 4),
                region=["Central", "East", "South", "West"][i % 4],
                segment=["Consumer", "Corporate", "Home Office"][i % 3],
                category=["Furniture", "Technology", "Office Supplies"][i % 3],
                product_id=str(i % 3),
                discount=["0", "0.1", "0.4"][i % 3],
                profit=[20, 5, -9][i % 3],
                quantity="1",
                sales=[100, 50, 200][i % 3],
            )
            if i == 1 and change:
                r.update(change)
            out.writerow(r)
    return path


@pytest.fixture
def rows(tmp_path):
    return read_rows(fixture_file(tmp_path))


@pytest.mark.parametrize(
    "change",
    [
        {"row_id": "0"},
        {"profit": "NaN"},
        {"sales": "bad"},
        {"order_date": "2017-02-30"},
        {"region": ""},
        {"discount": "1.2"},
    ],
)
def test_bad_input(tmp_path, change):
    with pytest.raises(ValueError):
        read_rows(fixture_file(tmp_path, change))


def test_schema_and_empty(tmp_path):
    f = tmp_path / "empty.csv"
    for header in ("a,b", ",".join(FIELDS)):
        f.write_text(header)
        with pytest.raises(ValueError):
            read_rows(f)


def test_totals(rows):
    t = measure(rows)
    assert (t["sales"], t["profit"], t["orders"], t["customers"]) == (5600, 256, 24, 4)
    assert t["margin"] == D(256) / 5600 and t["aov"] == D(5600) / 24
    assert (t["gross_loss"], t["loss_products"], t["loss_lines"]) == (144, 1, 16)


def test_filtered(rows):
    assert measure(rows, category="Furniture")["margin"] == D(".2")
    assert measure(rows, region="missing")["aov"] is None
    assert measure([dict(rows[0], sales=D(0))])["margin"] is None
    with pytest.raises(ValueError):
        measure(rows, unknown="x")


def test_story(rows):
    result = story(rows)
    assert result == story(rows)
    items = result["insights"]
    assert len(items) == 5 and "Furniture leads Office Supplies" in items[2]["headline"]
    assert "unchanged" in items[0]["headline"]
    assert list(figure(items[0]).data[0].y) == [1400] * 4
    assert figure(items[1]).layout.yaxis.tickformat == ".0%"
    with pytest.raises(ValueError):
        story(rows[:-1])


def test_reports(rows, tmp_path):
    report = story(rows)
    export(report, tmp_path)
    export(report, tmp_path)
    (tmp_path / "story.json").write_text("{}")
    with pytest.raises(ValueError, match="Story mismatch"):
        validate(report, tmp_path)


def test_negative_margin_display(rows, tmp_path):
    from pptx import Presentation

    report = story(rows)
    band = report["insights"][3]
    fig = figure(band)
    assert fig.layout.yaxis.range[0] < min(fig.data[0].y) < 0
    export(report, tmp_path)
    slide = Presentation(tmp_path / "executive.pptx").slides[5]
    chart = next(s.chart for s in slide.shapes if s.has_chart)
    assert chart.series[0].values[-1] < 0 and not chart.series[0].invert_if_negative
    assert all(
        p.get("val") == "0"
        for p in chart.series[0]._ser.xpath("c:dPt/c:invertIfNegative")
    )

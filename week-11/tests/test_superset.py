import csv

import pytest
from integrations.superset.dashboard import CHARTS, config, layout, reconcile
from integrations.superset.deploy import rows_csv


def test_grid():
    p = layout([(n, k[0]) for n, k in enumerate(CHARTS)])
    for row in p["GRID_ID"]["children"]:
        assert sum(p[c]["meta"]["width"] for c in p[row]["children"]) == 12


def test_reader_payload():
    row = dict(
        row_id=2,
        customer_id="C-private",
        order_id="O-private",
        order_date="2017-01-02",
        region="East",
        category="Tables",
        sub_category="A, B",
        segment="Office",
        sales=1,
        profit=-2,
        discount=0,
        quantity=3,
    )
    text = rows_csv([row, row])
    assert "private" not in text
    lines = list(csv.reader(text.splitlines()))
    assert len(lines[0]) == 12 and lines[0][6] == "A, B" and lines[1][1:3] == ["1", "1"]


def test_reconcile():
    reconcile([{"Revenue": 42}], "Revenue", None, {"total": 42})
    with pytest.raises(ValueError):
        reconcile([{"Margin": 0.15}], "Margin", None, {"total": 0.14})


def test_queries():
    for _, metric, dimension in CHARTS:
        form, ctx = config(2, metric, dimension)
        assert ctx["queries"][0]["metrics"] == [metric]
        assert form["datasource"] == "2__table"
        assert ctx["queries"][0]["columns"] == ([dimension] if dimension else [])

import pytest
from executive_reporting.brief import memo
from integrations.metabase.questions import CARDS, FILTERS, check_result, layout, query
from integrations.metabase.service import API


def test_grid_and_mappings():
    spec = layout(list(range(1, 9)), dict(region=1, category=2, segment=3))
    cells = set()
    for c in spec["dashcards"]:
        assert {m["parameter_id"] for m in c["parameter_mappings"]} == set(FILTERS)
        for y in range(c["row"], c["row"] + c["size_y"]):
            for x in range(c["col"], c["col"] + c["size_x"]):
                assert x < 24 and (x, y) not in cells
                cells.add((x, y))


def test_aggregations():
    fields = dict(sales=1, profit=2, order_key=3)

    def agg(k):
        return query(1, 2, fields, k, None)["query"]["aggregation"][0]

    assert agg("orders") == ["distinct", ["field", 3, None]]
    assert agg("margin") == ["*", 100.0, ["/", agg("profit"), agg("sales")]]
    assert len(CARDS) == 8


def test_reconciliation():
    check_result([["West", 14.94]], "margin", {"West": {"margin": 0.1494}})
    with pytest.raises(ValueError):
        check_result([["West", 0.1494]], "margin", {"West": {"margin": 0.1494}})
    with pytest.raises(ValueError):
        check_result([[100]], "sales", {"total": {"sales": 101}})


def test_existing_question(monkeypatch):
    api = API("3000")
    monkeypatch.setattr(
        api, "call", lambda path: {"data": [dict(name="Sales", id=42, model="card")]}
    )
    assert api.ensure("card", "Sales", dict(collection_id=3)) == 42


def test_exactly_five():
    with pytest.raises(ValueError):
        memo(dict(totals={}, insights=[]))

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from sql_catalog import inspect_scope  # noqa: E402
from sql_security import execute_readonly, validate_sql  # noqa: E402


def test_approved_schema():
    assert inspect_scope("Superstore")["table"] == "order_items"
    assert inspect_scope("NSE 500")["table"] == "nse500_companies"


@pytest.mark.parametrize("sql", [
    "DROP TABLE order_items",
    "DELETE FROM order_items",
    "UPDATE order_items SET sales=0",
    "INSERT INTO order_items(row_id) VALUES(1)",
    "SELECT * FROM order_items; SELECT * FROM order_items",
    "SELECT * FROM sqlite_stat1",
    "SELECT * FROM nse500_companies",
    "SELECT * FROM main.order_items",
    "ATTACH DATABASE 'x.db' AS x",
    "PRAGMA journal_mode=WAL",
    "SELECT * FROM order_items UNION SELECT * FROM order_items",
    "SELECT 1",
    "WITH order_items AS (SELECT 1 AS x) SELECT x FROM order_items",
])
def test_ast_denials(sql):
    with pytest.raises(ValueError):
        validate_sql(sql, "Superstore")


@pytest.mark.parametrize("sql", [
    "SELECT load_extension('invalid') FROM order_items",
    "SELECT readfile('invalid') FROM order_items",
    "SELECT randomblob(100000) FROM order_items",
])
def test_authorizer_denials(sql):
    with pytest.raises(ValueError):
        execute_readonly(sql, "Superstore")


def test_reference_total():
    answer = execute_readonly("SELECT SUM(sales) AS revenue FROM order_items", "Superstore")
    assert answer["rows"][0][0] == pytest.approx(2297200.8603)


def test_count_and_limit():
    assert execute_readonly("SELECT COUNT(*) FROM nse500_companies", "NSE 500")["rows"] == [[500]]
    answer = execute_readonly("SELECT product_name FROM order_items", "Superstore", limit=10)
    assert len(answer["rows"]) == 10 and answer["truncated"]


def test_scoped_cte():
    sql = "WITH totals AS (SELECT region, SUM(sales) AS sales FROM order_items GROUP BY region) SELECT region,sales FROM totals"
    assert len(execute_readonly(sql, "Superstore")["rows"]) == 4


def test_sql_page():
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file(str(ROOT / "app" / "app.py")).run(timeout=30)
    app.sidebar.radio[1].set_value("SQL Analyst").run(timeout=45)
    assert not app.exception
    assert any(x.label == "SQL business question" for x in app.text_input)


def test_semantic_prepare():
    from sql_security import execute_readonly
    with pytest.raises(ValueError):
        execute_readonly("SELECT SUM(profit) FROM order_items WHERE SUM(profit)<0", "Superstore", prepare_only=True)
    with pytest.raises(ValueError):
        execute_readonly("SELECT unknown_column FROM order_items", "Superstore", prepare_only=True)
    prepared = execute_readonly("SELECT COUNT(*) FROM order_items", "Superstore", prepare_only=True)
    assert prepared["prepared"] is True


def test_incomplete_question():
    from sql_catalog import validate_question
    for q in ("what", "please show me", "???", ""):
        with pytest.raises(ValueError):
            validate_question(q)
    assert validate_question("total loss") == "total loss"


def test_total_loss_definition():
    direct = execute_readonly("SELECT COALESCE(-SUM(profit),0) FROM order_items WHERE profit < 0", "Superstore")
    comparison = execute_readonly("SELECT SUM(CASE WHEN profit < 0 THEN -profit ELSE 0 END) FROM order_items", "Superstore")
    assert direct["rows"][0][0] > 0
    assert direct["rows"][0][0] == pytest.approx(comparison["rows"][0][0])

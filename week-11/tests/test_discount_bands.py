"""Guard the SQL/Python boundary at zero and twenty percent."""

import sqlite3
from pathlib import Path

import pytest
from integrations.metabase.questions import check_result


def test_view_labels():
    sql = (Path(__file__).resolve().parents[1] / "sql/reporting.sql").read_text()
    expression = sql.split("CASE WHEN discount=0", 1)[1].split(
        "END AS discount_band", 1
    )[0]
    with sqlite3.connect(":memory:") as db:
        rows = db.execute(
            "WITH sample(discount) AS (VALUES (0),(0.01),(0.20),(0.21)) SELECT CASE WHEN discount=0"
            + expression
            + " END FROM sample ORDER BY discount"
        ).fetchall()
    assert [row[0] for row in rows] == [
        "No discount",
        "Up to 20%",
        "Up to 20%",
        "Over 20%",
    ]


def test_wrong_band_and_sign_fail():
    expected = {"No discount": {"margin": 0.25}, "Over 20%": {"margin": -0.05}}
    check_result([["Over 20%", -5], ["No discount", 25]], "margin", expected)
    with pytest.raises(ValueError, match="Group mismatch"):
        check_result([["Over 20%", -5], ["None", 25]], "margin", expected)
    with pytest.raises(ValueError, match="KPI mismatch"):
        check_result([["Over 20%", 5], ["No discount", 25]], "margin", expected)

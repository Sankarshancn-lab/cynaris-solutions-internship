import hashlib
import sqlite3
from pathlib import Path

import duckdb
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize(
    "path,digest",
    [
        (
            "superstore/Sample - Superstore.csv",
            "58fb59c63089e564d835e4aabe19d371757de1137a5bf1888243ae386c4b7a97",
        ),
        (
            "nse500/ind_nifty500list.csv",
            "f010a10a22caf7cf7fbf7c61fa75a50976b568e0f5cea1bb485744aa1d818c23",
        ),
    ],
)
def test_source_hash(path, digest):
    assert hashlib.sha256((ROOT / "data/raw" / path).read_bytes()).hexdigest() == digest


def test_superstore(raw, stored):
    assert raw.shape == (9994, 21)
    assert raw.row_id.is_unique
    assert not raw.isna().any().any()
    pd.testing.assert_frame_equal(
        raw.sort_values("row_id").reset_index(drop=True),
        stored[raw.columns].sort_values("row_id").reset_index(drop=True),
        check_dtype=False,
    )
    assert raw.sales.sum() == pytest.approx(2297200.86, abs=0.01)
    assert raw.profit.sum() == pytest.approx(286397.02, abs=0.01)


def test_nse():
    expected = pd.read_csv(ROOT / "data/raw/nse500/ind_nifty500list.csv", dtype=str)
    expected.columns = ["company_name", "industry", "symbol", "series", "isin_code"]
    expected = expected.apply(lambda col: col.str.strip())
    with sqlite3.connect(
        (ROOT / "database/internship.db").as_uri() + "?mode=ro", uri=True
    ) as con:
        actual = pd.read_sql_query("SELECT * FROM nse500_companies", con)
    assert len(expected) == 500
    assert expected.symbol.is_unique and expected.isin_code.is_unique
    pd.testing.assert_frame_equal(
        expected.sort_values("symbol").reset_index(drop=True),
        actual.sort_values("symbol").reset_index(drop=True),
    )
    with duckdb.connect(str(ROOT / "database/analytics.duckdb"), read_only=True) as con:
        target = con.execute("SELECT * FROM nse500_companies ORDER BY symbol").df()
    pd.testing.assert_frame_equal(
        actual.sort_values("symbol").reset_index(drop=True), target, check_dtype=False
    )


def test_duckdb_transfer(stored):
    with duckdb.connect(str(ROOT / "database/analytics.duckdb"), read_only=True) as con:
        target = con.execute("SELECT * FROM order_items ORDER BY row_id").df()
    pd.testing.assert_frame_equal(
        stored.sort_values("row_id").reset_index(drop=True),
        target[stored.columns],
        check_dtype=False,
    )

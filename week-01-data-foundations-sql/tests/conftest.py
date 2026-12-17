import sqlite3
from pathlib import Path

import pandas as pd
import pytest

WEEK = Path(__file__).resolve().parents[1]
ROOT = WEEK.parent


@pytest.fixture(scope="session")
def raw():
    frame = pd.read_csv(
        ROOT / "data/raw/superstore/Sample - Superstore.csv",
        encoding="cp1252",
        dtype={"Postal Code": str},
    )
    frame.columns = frame.columns.str.lower().str.replace(r"[ -]+", "_", regex=True)
    for col in ("order_date", "ship_date"):
        frame[col] = pd.to_datetime(frame[col], format="%m/%d/%Y")
    return frame


@pytest.fixture(scope="session")
def stored():
    with sqlite3.connect(
        (ROOT / "database/internship.db").as_uri() + "?mode=ro", uri=True
    ) as con:
        assert con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        frame = pd.read_sql_query("SELECT * FROM order_items", con)
    for col in ("order_date", "ship_date"):
        frame[col] = pd.to_datetime(frame[col])
    return frame


@pytest.fixture
def export():
    return lambda name: pd.read_csv(WEEK / "outputs/exports" / f"{name}.csv")


@pytest.fixture
def sample():
    return lambda name: pd.read_csv(WEEK / "outputs/pipeline_sample" / f"{name}.csv")

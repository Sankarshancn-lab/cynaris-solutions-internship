"""Synthetic tests. These fixtures are never used for model evaluation."""

import sqlite3
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path

from day01.database import connect, scalar, schema, validate
from day01.reference import matches


class AccessTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "test.db"
        db = sqlite3.connect(path)
        db.executescript("""
            CREATE TABLE order_items(order_id TEXT, customer_id TEXT, sales REAL,
                                     profit REAL, quantity INTEGER, customer_name TEXT);
            INSERT INTO order_items VALUES ('a','x',3,1,1,'test'),('a','x',4,2,2,'test');
            CREATE TABLE other(value INTEGER);
        """)
        db.close()
        self.db = connect(path)
        self.addCleanup(self.db.close)

    def test_read_only(self):
        with self.assertRaises(sqlite3.OperationalError):
            self.db.execute("DELETE FROM order_items")

    def test_orders_and_items(self):
        self.assertNotIn("customer_name", schema(self.db))
        self.assertEqual(scalar(self.db, "SELECT count(*) FROM order_items"), 2)
        self.assertEqual(
            scalar(self.db, "SELECT count(distinct order_id) FROM order_items"), 1
        )

    def test_execution_limits(self):
        for sql in (
            "DELETE FROM order_items",
            "SELECT sum(sales) FROM order_items; SELECT 1",
            "SELECT count(customer_name) FROM order_items",
            "SELECT count(*) FROM other",
            "SELECT sales FROM order_items",
            "SELECT random()",
            "SELECT 1,2",
        ):
            with self.subTest(sql=sql), self.assertRaises((ValueError, sqlite3.Error)):
                scalar(self.db, sql)

    @unittest.skipUnless(
        find_spec("sqlglot"), "SQLGlot unavailable in this interpreter"
    )
    def test_sql_parser(self):
        validate("SELECT COUNT(*) FROM order_items")
        validate("SELECT SUM(sales) FROM order_items")
        for sql in (
            "SELECT sales FROM order_items",
            "SELECT SUM(sales) FROM other",
            "SELECT COUNT(customer_name) FROM order_items",
            "SELECT 1; SELECT 2",
            "SELECT SUM(sales) FROM order_items JOIN other ON 1=1",
        ):
            with self.subTest(sql=sql), self.assertRaises(ValueError):
                validate(sql)

    def test_precision(self):
        self.assertTrue(matches(1, 1.234, 1.23))
        self.assertFalse(matches(0, 2.001, 2))

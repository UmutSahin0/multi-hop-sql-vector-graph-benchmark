"""Offline backend contract checks using four tiny records and one stock posting."""

import json
import sqlite3
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

from stores import E5, REVISION, Stores


def fixture(folder):
    schema = (Path(__file__).resolve().parents[1] / "exp11_erp" / "schema.sql").read_text(
        encoding="utf8"
    )
    with sqlite3.connect(folder / "erp.sqlite") as db:
        db.executescript(schema)
        db.execute("INSERT INTO customers VALUES ('C','Example','West')")
        db.execute("INSERT INTO tickets VALUES ('T','C','2026-01-01','low voltage')")
        db.execute("INSERT INTO work_orders VALUES ('U','pressing','2026-01-04','L','quiet')")
        db.execute(
            "INSERT INTO work_orders VALUES ('W','inspection','2026-01-05','M','inspection passed')"
        )
        db.execute("INSERT INTO material_issues VALUES ('W','A',20,'U',NULL)")
    db.close()
    nodes = [
        {"id": "C", "account": "C", "table": "customers", "name": "Example", "city": "West"},
        {"id": "T", "ticket": "T", "account": "C", "table": "tickets", "opened": "2026-01-01"},
        {
            "id": "U",
            "lot": "U",
            "table": "work_orders",
            "operation": "pressing",
            "closed": "2026-01-04",
            "line": "L",
        },
        {
            "id": "W",
            "lot": "W",
            "table": "work_orders",
            "operation": "inspection",
            "closed": "2026-01-05",
            "line": "M",
        },
    ]
    docs = [
        {"table": n["table"], "id": n["id"], "text": t}
        for n, t in zip(nodes[1:], ["low voltage", "quiet", "inspection passed"], strict=True)
    ]
    edges = [
        {"from": "T", "to": "C", "kind": "account"},
        {"from": "W", "to": "U", "kind": "material", "feeder": "A", "kg": 20},
    ]
    out = folder / "derived"
    out.mkdir()
    for name, values in (("nodes", nodes), ("edges", edges), ("documents", docs)):
        (out / (name + ".jsonl")).write_text("\n".join(map(json.dumps, values)), encoding="utf8")
    (out / "encoding.json").write_text(json.dumps({"model": E5, "revision": REVISION}), encoding="utf8")
    np.save(out / "text.npy", np.eye(3, 384, dtype=np.float32))
    vectors = np.eye(4, 256, dtype=np.float32)
    vectors[3, 2:4] = [0.8, 0.6]
    np.save(out / "nodes.npy", vectors)


class StoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        folder = Path(directory.name)
        fixture(folder)
        cls.stores = Stores(folder)
        cls.call = cls.stores.call

    def test_real_sql_and_grounded_ids(self):
        sql = "SELECT ticket, account FROM tickets JOIN customers USING(account) WHERE city='West'"
        records = self.call("sql", "sql_select", {"sql": sql})
        self.assertEqual([r["id"] for r in records], ["T", "C"])
        self.assertEqual(records[0]["complaint"], "low voltage")
        self.assertEqual(self.call("sql", "sql_select", {"sql": "SELECT 'made up' AS ticket"}), [])
        self.assertEqual(self.call("sql", "sql_select", {"sql": sql, "table": "tickets"})[0]["id"], "T")

    def test_rejected_sql(self):
        for sql in (
            "PRAGMA user_version",
            "ATTACH ':memory:' AS aux",
            "DELETE FROM tickets",
            "SELECT name FROM sqlite_master",
            "SELECT * FROM pragma_table_info('tickets')",
            "SELECT 1; SELECT 2",
            "WITH RECURSIVE i(n) AS (VALUES(0) UNION ALL SELECT n+1 FROM i) SELECT max(n) FROM i",
        ):
            with self.subTest(sql=sql), self.assertRaises(ValueError):
                self.call("sql", "sql_select", {"sql": sql})

    def test_stock_parity_and_independence(self):
        inputs = [
            ("sql", "sql_select", {"sql": "SELECT lot FROM work_orders WHERE lot='W'"}),
            ("vector", "metadata", {"filters": {"id": ["W"]}}),
            ("graph", "nodes", {"ids": ["W"]}),
            ("graph_embedding", "nodes", {"ids": ["W"]}),
        ]
        expected = [{"feeder": "A", "source_lot": "U", "kg": 20, "receipt": None}]
        for args in inputs:
            row = self.call(*args)[0]
            self.assertEqual(row["issues"], expected)
            row["issues"].clear()
            self.assertEqual(self.call(*args)[0]["issues"], expected)
        with ThreadPoolExecutor(4) as pool:
            result = list(pool.map(lambda args: self.call(*args)[0]["id"], inputs * 3))
        self.assertEqual(result, ["W"] * 12)

    def test_graph_direction_and_structure(self):
        r = self.call("graph", "neighbors", {"ids": ["U"], "direction": "in", "include_seeds": False})
        self.assertEqual([v["id"] for v in r], ["W"])
        self.assertEqual(self.call("graph", "neighbors", {"ids": ["U"], "include_seeds": False}), [])
        result = self.call("graph_embedding", "similar_nodes", {"ids": ["W"], "limit": 1})
        self.assertEqual(result[0]["id"], "U")
        self.assertAlmostEqual(result[0]["score"], 0.8)
        for method in ("graph", "sql", "vector"):
            with self.assertRaises(ValueError):
                self.call(method, "similar_nodes", {"ids": ["U"]})

    def test_vector_ranking_and_filters(self):
        with patch.object(self.stores, "_encode", return_value=np.eye(1, 384, dtype=np.float32)[0]):
            self.assertEqual(
                self.call("vector", "text_search", {"query": "voltage", "limit": 1})[0]["id"], "T"
            )
            rows = self.call(
                "vector",
                "text_search",
                {"query": "voltage", "table": "work_orders", "filters": {"line": "L"}},
            )
            self.assertEqual([r["id"] for r in rows], ["U"])
        self.assertEqual(len(self.call("vector", "metadata", {"filters": {"id": ["W", "U"]}})), 2)
        with self.assertRaises(ValueError):
            self.call("vector", "metadata", {"filters": {"hops": 2}})

"""Offline runner tests. No model or API required."""

import json
import unittest

import numpy as np

from report14 import table
from run14 import METHODS, gate, grounded
from stores14 import Session, walk


class RetrievalTests(unittest.TestCase):
    def test_layer_priority_only(self):
        graph = [[(1, "a"), (2, "b")], [(3, "c")], [(3, "d")], [(0, "e")], []]
        self.assertEqual(walk(0, 3, graph.__getitem__)[:2], ([0, 1, 3], ["a", "c"]))
        features = np.array([[0, 0], [1, 0], [0, 1], [0, 1], [0, 0]])
        self.assertEqual(
            walk(0, 3, graph.__getitem__, features), ([0, 2, 3], ["b", "d"], 2, 1, 2)
        )
        self.assertEqual(walk(0, 4, graph.__getitem__, features)[:2], ([], []))

    def test_tool_scope(self):
        class StandIn:
            tools = help = None

            def __init__(self):
                self.docs = {"a": "one", "b": "two"}

            def search(self, *_):
                return ["a", "b"]

        store = StandIn()
        session = Session(store)
        session.call("sql", "search", {"query": "one"})
        with self.assertRaises(ValueError):
            Session(store).call("sql", "route", {"source": "a", "target": "b"})

    def test_evidence_and_feasibility(self):
        data = {"id": "route/a/b", "path": ["a", "b"], "fields": ["Suggests"]}
        content = json.dumps({"records": [data]})
        t = {
            "status": "submit",
            "response": {"path": data["path"], "fields": data["fields"]},
            "turns": [{"request": {"messages": [{"content": content}]}}],
            "metrics": [{"tool": "search"}, {"tool": "route", "layers": 2}],
        }
        rows = [{**t, "method": m} for m in METHODS for _ in range(4)]
        self.assertTrue(gate(rows))
        self.assertFalse(gate(rows[1:]))
        self.assertFalse(gate([{**x, "metrics": []} for x in rows]))
        self.assertFalse(
            grounded({**t, "response": {"path": ["a", "b"], "fields": ["Depends"]}})
        )
        empty = {"records": [{"id": "route/a/b", "fields": [], "path": []}]}
        t["turns"][0]["request"]["messages"][0]["content"] = json.dumps(empty)
        self.assertFalse(gate(rows))

    def test_cost_denominators(self):
        from collections import defaultdict

        rows = [
            defaultdict(int, method="sql", correct=c, input=i, output=o)
            for c, i, o in [(1, 30, 2), (0, 10, 3)]
        ]
        self.assertEqual(table(rows, "test")["input_per_success"], 40)
        self.assertEqual(table(rows, "test")["input_successful_only"], 30)
        self.assertIsNone(table(rows[1:], "test")["output_per_success"])

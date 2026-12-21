import unittest
from pathlib import Path

from results_erp import matches, prediction, trace
from retrieve_erp import target
from snapshot_erp import replay


class BenchmarkTests(unittest.TestCase):
    def test_credit_rounding_and_cap(self):
        args = {"supplier": "Sample", "kg": 1, "cents_per_kg": 101, "rate": 50, "cap": 5}
        self.assertEqual(prediction(args)["usd"], "0.51")
        self.assertEqual(prediction({**args, "cap": "0.40"})["usd"], "0.40")
        self.assertIsNone(prediction({"supplier": "Sample"}))
        self.assertTrue(matches("USD 7.1", "7.10"))
        self.assertFalse(matches({"supplier": "Other", "usd": "0.51"}, prediction(args)))

    def test_trace_respects_missing_branch(self):
        rows = {
            "CS-0": {"links": {"FV-1": "FV-1"}},
            "FV-1": {"links": {"next": "WO-1"}},
            "WO-1": {"links": {"A": "GR-1", "B": None}},
            "GR-1": {},
        }
        self.assertEqual(trace(rows, {"visit": "FV-1", "feeds": "A"}), list(rows))
        self.assertEqual(trace(rows, {"visit": "FV-1", "feeds": "B"}), list(rows)[:-1])
        self.assertEqual(trace(rows, {"visit": "FV-2", "feeds": "B"}), ["CS-0"])

    def test_visible_text_sets_goal(self):
        self.assertEqual(
            target("Who attended to the customer's complaint under CS-123456?"), "field_visits"
        )
        self.assertEqual(target("Which supplier owes the credit?"), "agreements")
        with self.assertRaises(ValueError):
            target("CS-123456")

    def test_snapshot(self):
        replay(Path(__file__).resolve().parent / "results")

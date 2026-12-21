"""Synthetic design and accounting checks only. No API calls or benchmark data."""

import csv
import math
import unittest
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

from stats12 import BLOCKS, DEPTHS, FORKS, METHODS, precision_plan, summarize


def sample():
    for b, h, f, m in product(range(BLOCKS), DEPTHS, FORKS, METHODS):
        # Only one cell succeeds in half the blocks. Every other result failed.
        hit = b < 60 and h == 20 and f == 3 and m == "graph"
        yield {
            "block": b,
            "hops": h,
            "forks": f,
            "method": m,
            "id": f"case-{b}-{h}-{f}",
            "status": "ok" if hit else "timeout",
            "strict": hit,
            "correct": hit,
            "inputs_ok": hit,
            "covered": hit,
            "traced": hit,
            "input": 20 if hit else 10,
            "output": 5,
            "text_queries": 1,
            "node_queries": 0,
            "calls": 2,
            "retrieval_ms": 1.0,
            "total_ms": 2.5,
        }


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


class TestStatistics(unittest.TestCase):
    def test_plan(self):
        plan = precision_plan()
        typical = next(p for p in plan if p["assumed_sd"] == 0.50)
        self.assertAlmostEqual(typical["mde80_pp"], 12.89177, places=4)
        self.assertAlmostEqual(typical["power_at_target"], 0.903154, places=5)
        threshold = typical["max_sd_for_target_at_80pct"]
        self.assertAlmostEqual(threshold, 0.5817665, places=6)
        self.assertAlmostEqual(
            next(p["power_at_target"] for p in plan if p["assumed_sd"] == threshold), 0.8
        )

    def test_paired_block_and_usage(self):
        with TemporaryDirectory() as directory:
            out = Path(directory)
            result = summarize(sample(), out)
            self.assertEqual(result["role"], "primary")
            self.assertEqual(result["effect_pp"], 25)
            self.assertEqual(result["positive_blocks"], 60)
            sd = 0.25 * math.sqrt(120 / 119)
            self.assertAlmostEqual(result["block_sd"], sd)
            self.assertAlmostEqual(result["ci95_high_pp"], 25 + 1.980099876 * 100 * sd / math.sqrt(120))
            self.assertLess(result["boot95_low_pp"], 25)
            self.assertGreater(result["boot95_high_pp"], 25)
            stats = read(out / "metrics.csv")
            self.assertEqual(len(stats), 36)
            cell = next(
                r for r in stats if r["method"] == "graph" and r["hops"] == "20" and r["forks"] == "3"
            )
            self.assertEqual(float(cell["input_per_strict"]), 30)
            self.assertEqual(float(cell["input_strict_only"]), 20)
            self.assertEqual(float(cell["output_per_strict"]), 10)
            self.assertEqual(cell["strict_pct_vs_sql"], "")
            self.assertEqual(cell["calls_sum"], "240")
            self.assertEqual(float(cell["total_ms_mean"]), 2.5)
            self.assertTrue(all(r["input_per_strict"] == "" for r in stats if r["method"] == "sql"))
            self.assertEqual(sum(int(r["n"]) for r in read(out / "statuses.csv")), 1920)
            comparisons = read(out / "contrasts.csv")
            self.assertEqual(sum(r["role"] == "primary" for r in comparisons), 1)
            self.assertEqual(len(comparisons), 9)
            self.assertEqual(len(read(out / "block_effects.csv")), 360)
            stable = next(
                r for r in comparisons if r["contrast"] == "vector_minus_sql" and r["forks"] == "all"
            )
            self.assertEqual(stable["ci_method"], "hoeffding")
            self.assertGreater(float(stable["ci95_high_pp"]), 0)
            self.assertEqual(stable["boot95_high_pp"], "")
            self.assertEqual(summarize(reversed(list(sample())), out), result)

    def test_integrity(self):
        data = list(sample())
        with TemporaryDirectory() as directory:
            out = Path(directory)
            for rows in (data[1:], data + [data[0]], data[16:]):
                with self.assertRaises(ValueError):
                    summarize(rows, out)
            for changed in (
                {"id": "other"},
                {"method": "unknown"},
                {"input": -1},
                {"strict": True},
                {"total_ms": float("nan")},
                {"retrieval_ms": 35},
                {"forks": 9},
            ):
                with self.subTest(changed=changed), self.assertRaises(ValueError):
                    summarize([{**data[0], **changed}, *data[1:]], out)
            self.assertEqual(list(out.iterdir()), [])

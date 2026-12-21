"""Offline budget and evidence accounting checks, with no client or secrets."""

import json
import unittest
from copy import deepcopy

from budget13 import MODEL, Limits, attempt, compact

SUBMIT = {"name": "submit", "input_schema": {"type": "object"}}


class Store:
    def __init__(self):
        self.queries = []
        self.row = {
            "id": "x",
            "table": "work_orders",
            "issues": [{"feeder": "A", "source_lot": "not-visible"}],
        }

    def tools(self, method):
        return [{"name": "read", "description": "test only"}]

    def help(self, method):
        return "INSTRUCTIONS"

    def call(self, method, name, args):
        key = args["key"]
        self.queries.append(key)
        if key == "invalid":
            raise ValueError("unavailable")
        if key == "x":
            return [self.row]
        if key == "big":
            return [{"id": key, "pdf": "x" * 5000}]
        return [{"id": key}]


def tool(key):
    name = "submit" if key == "done" else "read"
    return {
        "type": "tool_use",
        "id": "tool-" + key,
        "name": name,
        "input": {"key": key},
    }


def reply(number, *keys, **extra):
    return {
        "model": MODEL,
        "request_id": str(number),
        "stop": "tool_use",
        "input": 100,
        "output": 10,
        "content": [tool(key) for key in keys],
        **extra,
    }


def state(request):
    return json.loads(request["messages"][0]["content"])


class TestBudget(unittest.TestCase):
    def setUp(self):
        self.store = Store()
        self.sent = []
        self.counted = []

    def simulate(self, *replies, estimate=None, **kwargs):
        def count(request, left):
            self.assertGreater(left, 0)
            self.counted.append(deepcopy(request))
            return estimate(request) if estimate else 100

        def complete(request, left):
            self.assertGreater(left, 0)
            self.assertIn(request, self.counted)
            self.sent.append(deepcopy(request))
            return replies[len(self.sent) - 1]

        return attempt(
            self.store, "fake", "Question", complete, count, SUBMIT, **kwargs
        )

    def test_snapshots_dedup_revisit_and_coverage(self):
        first = reply(1, "x")
        result = self.simulate(
            first, reply(2, "invalid"), reply(3, "x", "y"), reply(4, "done")
        )
        self.assertEqual(result["status"], "submit")
        self.assertEqual(result["seen"], ["x", "x/A", "y"])
        self.assertEqual(self.store.queries, ["x", "invalid", "x", "y"])
        self.assertEqual(result["input"], 400)
        self.assertEqual(result["output"], 40)
        self.assertEqual([r["id"] for r in state(self.sent[-1])["records"]], ["x", "y"])
        self.assertEqual(state(self.sent[2])["last_queries"][0]["error"], "unavailable")
        self.assertTrue(all(len(req["messages"]) == 1 for req in self.sent))
        self.assertEqual(
            state(self.sent[-1])["remaining_before_request"],
            {"turns": 25, "queries": 36, "input": 179700, "output": 14970},
        )
        first["content"][0]["input"]["key"] = "changed"
        self.store.row["id"] = "changed"
        event = result["turns"][0]
        self.assertEqual(event["reply"]["content"][0]["input"]["key"], "x")
        self.assertEqual(event["results"][0]["payload"]["rows"][0]["id"], "x")
        self.assertEqual(event["request"], self.sent[0])

    def test_evict_whole_rows_and_preserve_seen(self):
        result = self.simulate(
            reply(1, "x"), reply(2, "y", "z"), reply(3, "done"), limits=Limits(memory=1)
        )
        self.assertEqual(result["seen"], ["x", "x/A", "z"])
        self.assertEqual(result["turns"][-1]["visible"], ["z"])
        self.assertEqual(state(self.sent[-1])["records"], [{"id": "z"}])
        self.assertEqual(state(self.sent[-1])["evicted"], ["x", "y"])
        self.assertEqual(len(result["turns"][1]["results"]), 2)

    def test_serialized_request_for_oversized_payload(self):
        result = self.simulate(
            reply(1, "big"),
            reply(2, "done"),
            limits=Limits(input=2000, turns=2, margin=0),
            estimate=lambda request: len(compact(request)),
        )
        self.assertEqual(result["status"], "submit")
        self.assertTrue(any(len(compact(req)) > 2000 for req in self.counted))
        self.assertTrue(all(len(compact(req)) <= 2000 for req in self.sent))
        self.assertEqual(result["seen"], [])
        self.assertIn("big", state(self.sent[-1])["evicted"])
        self.assertEqual(
            len(result["turns"][0]["results"][0]["payload"]["rows"][0]["pdf"]), 5000
        )

    def test_forced_final_by_budget(self):
        for options in [{"turns": 1}, {"queries": 0}, {"input": 199}, {"output": 1024}]:
            with self.subTest(options=options):
                self.sent.clear()
                result = self.simulate(
                    reply(1, "done"), limits=Limits(margin=0, **options)
                )
                self.assertEqual(result["status"], "submit")
                self.assertTrue(state(self.sent[0])["final"])
                self.assertNotIn("read", [t["name"] for t in self.sent[0]["tools"]])

    def test_input_reservation_and_output_cap(self):
        result = self.simulate(
            reply(1, "x"),
            reply(2, "done"),
            limits=Limits(input=220, margin=10, output=1150, final_output=1024),
        )
        first, last = result["turns"]
        self.assertEqual(first["reserved_input"], 110)
        self.assertEqual(first["request"]["max_tokens"], 126)
        self.assertTrue(last["final"])
        self.assertEqual(last["request"]["max_tokens"], 1024)

    def test_eviction_list_cannot_consume_final_reserve(self):
        rows = [{"id": f"{i:012x}"} for i in range(12)]
        self.store.call = lambda *_: rows
        sent = []

        def count(request, _):
            return len(compact(request))

        def complete(request, left):
            sent.append(request)
            return reply(
                len(sent), "x" if len(sent) == 1 else "done", input=count(request, left)
            )

        trial = attempt(
            self.store,
            "fake",
            "Question",
            complete,
            count,
            SUBMIT,
            limits=Limits(input=1929, turns=2),
        )
        self.assertEqual(trial["status"], "submit")
        self.assertEqual(len(sent), 2)
        self.assertLessEqual(trial["input"], 1929)
        self.assertTrue(state(sent[-1])["final"])
        removed = trial["turns"][-1]["evicted"]
        self.assertEqual(state(sent[-1])["evicted"], len(removed))
        self.assertEqual(set(removed) | set(trial["seen"]), {r["id"] for r in rows})
        self.assertTrue(removed)

    def test_invalid_counts_or_usage_never_pass(self):
        for count in [0, -3, True, 1.4, None]:
            with self.subTest(count=count):
                result = self.simulate(estimate=lambda _, n=count: n)
                self.assertEqual(result["status"], "invalid_count")
                self.assertFalse(self.sent)
        for usage in [
            {"input": False},
            {"output": 0},
            {"input": -5},
            {"output": 1.0},
            {"input": 165},
            {"output": 1025},
            {"stop": "max_tokens"},
            {"model": "unknown"},
        ]:
            with self.subTest(usage=usage):
                self.sent.clear()
                result = self.simulate(reply(1, "done", **usage))
                self.assertNotEqual(result["status"], "submit")
                self.assertEqual(result["response"], {})

    def test_no_query_after_budget_and_no_partial_batch(self):
        result = self.simulate(reply(1, "x", "y"), limits=Limits(queries=1))
        self.assertEqual(result["status"], "query_limit")
        self.assertEqual(self.store.queries, [])
        self.sent.clear()
        result = self.simulate(reply(1, "x"), limits=Limits(turns=1))
        self.assertNotEqual(result["status"], "submit")
        self.assertEqual(self.store.queries, [])

    def test_no_call_if_no_preflight_budget(self):
        result = self.simulate(limits=Limits(input=99, margin=0))
        self.assertEqual(result["status"], "token_limit")
        self.assertFalse(self.sent)

    def test_timeout_during_count(self):
        now = [0]

        def delayed(_):
            now[0] = 1000
            return 100

        result = self.simulate(estimate=delayed, clock=lambda: now[0])
        self.assertEqual(result["status"], "timeout")
        self.assertFalse(self.sent)

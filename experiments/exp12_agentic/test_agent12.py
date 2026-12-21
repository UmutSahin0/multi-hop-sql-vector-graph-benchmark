import unittest

from agent12 import INPUT, METHODS, MODEL, TURNS, attempt, show
from run12 import blockers


class Fake:
    def __init__(self):
        self.actions = []

    def tools(self, method):
        return []

    def help(self, method):
        return "Test"

    def call(self, method, name, args):
        self.actions.append(args["key"])
        if args["key"] == "typo":
            raise ValueError("unknown")
        return [
            {
                "id": args["key"],
                "table": "work_orders",
                "issues": [{"feeder": "B", "receipt": "unknown"}],
            }
        ]


def fake_call(name, fields, counter, total=100):
    return {
        "request_id": str(counter),
        "model": MODEL,
        "input": total,
        "output": 10,
        "stop": "tool_use",
        "content": [{"type": "tool_use", "id": "id" + str(counter), "name": name, "input": fields}],
    }


class TestAgent(unittest.TestCase):
    def test_backtrack_and_no_cache(self):
        requests = []

        def complete(request, _):
            n = (len(request["messages"]) - 1) // 2
            requests.append(n)
            if n == 0:
                self.assertEqual(request["messages"], [{"role": "user", "content": "single question"}])
            if n == 4:
                return fake_call("submit", {}, n)
            return fake_call("read", {"key": ["root", "typo", "root", "other"][n]}, n)

        for method in METHODS:
            db = Fake()
            result = attempt(db, method, "single question", complete)
            self.assertEqual(db.actions, ["root", "typo", "root", "other"])
            self.assertEqual(result["seen"], ["other", "other/B", "root", "root/B"])
            self.assertEqual(result["input"], 500)
            self.assertEqual(result["output"], 50)
        self.assertEqual(requests, list(range(5)) * 4)

    def test_token_limit(self):
        result = attempt(Fake(), "sql", "q", lambda *_: fake_call("submit", {}, 1, INPUT + 1))
        self.assertEqual(result["status"], "token_limit")

    def test_total_limit(self):
        result = attempt(Fake(), "sql", "q", lambda *_: fake_call("read", {"key": "case"}, 1))
        self.assertEqual(result["calls"], TURNS)
        self.assertEqual(result["status"], "query_limit")

    def test_no_evidence_on_clip(self):
        self.assertEqual(show([{"id": "secret", "table": "agreements", "pdf": "x" * 15000}])[1], set())

    def test_gate_rejects_unused_embeddings(self):
        rows = [
            {
                "method": m,
                "forks": 3,
                "hops": 20,
                "dense_hits": 0,
                "structural_hits": 0,
                "tools": ["lookup"],
                "strict": True,
            }
            for m in METHODS
        ]
        self.assertEqual(len(blockers(rows)), 2)

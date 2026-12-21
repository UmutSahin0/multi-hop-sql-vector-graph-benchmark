import inspect
import re
import unittest
from unittest.mock import Mock

from bench import Engine, parse_question, walk
from metrics import evaluate
from protocol import HERE, METHODS


class TestReplacements(unittest.TestCase):
    def test_questions_do_not_encode_intermediate_ids_or_depth(self):
        keys, questions, _ = evaluate(HERE / "results")
        self.assertEqual({k["hops"] for k in keys.values()}, set(range(1, 21)))
        self.assertEqual(len(questions), 60)
        self.assertEqual(
            list(inspect.signature(Engine.resolve).parameters), ["self", "method", "question"]
        )
        for q in questions:
            self.assertEqual(set(q), {"topic", "number", "id"})
            start = keys[q["id"]]["path"][0]
            self.assertEqual(parse_question(q["number"]), (start, None, None))
            self.assertEqual(re.findall(r"RFC\s*(\d+)", q["number"]), [start[3:]])
            self.assertNotRegex(q["topic"], r"(?i)RFC\s*\d+|\bhops?\b")
            doc, date, topic = parse_question(q["topic"])
            self.assertIsNone(doc)
            self.assertRegex(date, r"^[A-Z][a-z]+ \d{4}$")
            self.assertTrue(topic)

    def test_follow_to_end_without_depth_or_key(self):
        e = Engine.__new__(Engine)
        e.ids = {"RFC5", "RFC6", "RFC7"}
        lookup = Mock(side_effect={"RFC5": ["RFC6"], "RFC6": ["RFC7"], "RFC7": []}.get)
        e.next_graph = e.next_vector = e.next_sql = lookup
        for method in METHODS:
            r = e.resolve(method, "Which RFC ultimately superseded RFC 5?")
            self.assertEqual(r["path"], ["RFC5", "RFC6", "RFC7"])
            self.assertEqual(r["answer"], "RFC7")
            self.assertEqual((r["text_queries"], r["node_queries"]), (0, 0))

    def test_unknown_ambiguous_and_corrupt_links(self):
        self.assertEqual(walk("a", {}.get), ([], "missing"))
        self.assertEqual(walk("a", {"a": ["a"]}.get), (["a"], "cycle"))
        self.assertEqual(walk("a", {"a": ["b", "c"]}.get), (["a"], "branch"))
        self.assertEqual(walk(None, {}.get), ([], "unresolved"))

    def test_published_runs(self):
        _, _, rows = evaluate(HERE / "results")
        self.assertEqual(len(rows), 480)
        for r in rows:
            if r["mode"] == "number":
                self.assertTrue(r["complete"])
                self.assertEqual(r["node_queries"] + r["text_queries"], 0)
            if r["method"] == "sql":
                self.assertEqual(r["node_queries"] + r["text_queries"], 0)
        self.assertTrue(any(r["node_queries"] for r in rows if r["method"] == "graph_embedding"))

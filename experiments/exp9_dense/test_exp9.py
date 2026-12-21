"""No network access or language model needed."""

import re
import unittest
from collections import Counter

import networkx as nx
import numpy as np
from answer import HERE, QUESTION_EN, expected, lines, payload, read
from archive import build_graph, source, store
from long_report import prefix_table, scored
from report import groups, score, validate
from topology import project


class Tests(unittest.TestCase):
    def test_long_questions_and_comparison(self):
        directory = HERE / "results"
        keys, rows = scored(directory, True)
        questions = read(HERE / "questions_long.json")
        self.assertEqual(Counter(c["hops"] for c in questions), dict.fromkeys(range(16, 21), 4))
        self.assertEqual({q["id"] for q in questions}, set(keys))
        self.assertTrue(set(keys).isdisjoint(c["id"] for c in read(HERE / "key.json")))
        clues = {}
        for base, quiz in [("key.json", "questions.json"), ("key_long.json", "questions_long.json")]:
            paths = {c["id"]: c["path"] for c in read(HERE / base)}
            for q in read(HERE / quiz):
                self.assertEqual(len(q["en"]), q["hops"])
                for doc, hint in zip(paths[q["id"]], q["en"], strict=True):
                    self.assertNotRegex(hint, r"(?i)\bRFC\s*\d+")
                    self.assertEqual(clues.setdefault(doc, hint), hint)
        self.assertEqual(sum("success" in r for r in rows), 80)
        prefixes = lines(directory / "prefixes.jsonl")
        prefix_table(prefixes, keys, rows)
        with self.assertRaises(ValueError):
            prefix_table(prefixes[:-1], keys, rows)
        _, base = scored(directory, False)
        joint = list(groups([r for r in base + rows if r["hops"] >= 15], 6, origin=15))
        self.assertEqual(len(joint), 8)
        self.assertTrue(all(r["n"] == 24 and r["hops"] == "15–20" for r in joint))

    def test_clues_and_key(self):
        cases = read(HERE / "questions.json")
        keys = read(HERE / "key.json")
        self.assertEqual(Counter(c["hops"] for c in cases), dict.fromkeys(range(1, 16), 4))
        for c, key in zip(cases, keys, strict=True):
            self.assertEqual(c["id"], key["id"])
            self.assertEqual(len(set(key["path"])), c["hops"])
            self.assertEqual(len(key["answer"]), c["hops"] + 1)
            for lang in ("tr", "en"):
                self.assertEqual(len(c[lang]), c["hops"])
                self.assertFalse(any(re.search(r"\bRFC\s*\d+", word, re.IGNORECASE) for word in c[lang]))

    def test_relations_from_xml(self):
        raw = b"""<index>
            <rfc-entry><doc-id>RFC1</doc-id><title>Old</title></rfc-entry>
            <rfc-entry><doc-id>RFC2</doc-id><title>New</title>
            <obsoletes><doc-id>RFC1</doc-id></obsoletes></rfc-entry>
            </index>"""
        db = store(raw)
        self.addCleanup(db.close)
        self.assertEqual(
            {x[0] for x in db.execute("SELECT name FROM sqlite_schema WHERE type='table'")},
            {"publications", "files"},
        )
        records = source(db)
        self.assertTrue(build_graph(records).has_edge("RFC1", "RFC2"))
        self.assertEqual(expected(["RFC1", "RFC2"], records), ["1", "2", "1"])
        self.assertEqual(expected(["RFC2", "RFC1"], records), ["2", "1", "1"])

    def test_structural_embedding(self):
        g = nx.path_graph(6)
        g.add_node(7)
        nodes, values = project(g)
        self.assertEqual(nodes, list(range(6)))
        np.testing.assert_allclose(np.linalg.norm(values, axis=1), 1, atol=1e-6)
        g.nodes[1]["title"] = "changed text"
        np.testing.assert_allclose(values, project(g)[1])
        g.add_edge(0, 4)
        self.assertFalse(np.allclose(values, project(g)[1]))

    def test_results(self):
        keys = {k["id"]: k for k in read(HERE / "key.json")}
        rows = lines(HERE / "results/search.jsonl")
        answers = lines(HERE / "results/answers.jsonl")
        score(rows, keys, answers)
        self.assertEqual(len(rows), 1440)
        self.assertEqual(sum("success" in r for r in rows), 240)
        english = lines(HERE / "results/answers_en.jsonl")
        with self.assertRaises(ValueError):
            validate(rows, keys, english)
        score(rows, keys, english, "en")
        self.assertEqual(sum("success" in r for r in rows), 480)
        summaries = [g for g in groups(rows, 5) if "correct" in g]
        self.assertEqual(len(summaries), 24)
        for g in summaries:
            self.assertEqual(g["n"], 20)
            self.assertLessEqual(g["correct"], g["last_line_correct"])
        with self.assertRaises(ValueError):
            validate(rows[:-1] + [rows[0]], keys, answers)
        paths = {(r["id"], r["lang"], r["method"]): r["path"] for r in rows if r["pdf"]}
        for r in rows:
            if r["method"] == "graph_embedding" and r["hops"] == 1:
                self.assertEqual(r["node_queries"], 0)
            if r["method"] == "sql_dense":
                self.assertEqual(r["path"], paths[r["id"], r["lang"], "graph"])
            if r["method"] == "sql" and r["pdf"]:
                self.assertEqual(r["path"], paths[r["id"], r["lang"], "lex_graph"])

    def test_english_prompt(self):
        data = {"RFC1": ("A title", "Text", {"updates": [], "obsoletes": []})}
        msg = payload(data, ["RFC1"], ["A clue"], "en")
        self.assertTrue(msg.startswith(QUESTION_EN))
        self.assertIn('"clues": ["A clue"]', msg)
        self.assertIn('"records"', msg)


if __name__ == "__main__":
    unittest.main()

"""Small, offline fixture tests. The full snapshot is checked by audit14.py."""

import unittest
from collections import defaultdict

import numpy as np
from scipy import sparse

from audit14 import inventory, mandatory, normalized, score
from corpus14 import graph, parse, role_vectors, targets


def row(name, depends="", version="1"):
    return name, version, "amd64", "utils", "", "", depends, "", "Text"


class TestCatalog(unittest.TestCase):
    def test_required_nodes_exclude_ties(self):
        prev = {0: [], 1: [0], 2: [1], 3: [1], 4: [2, 3]}
        self.assertEqual(mandatory(prev, {0: 0, 1: 1, 2: 2, 3: 2, 4: 3}, 0, 4), {1})
        self.assertIn(
            normalized("example-name.2"), normalized("The Example Name 2 suite")
        )

    def test_continuation(self):
        raw = "Package: foo\nDescription-en: first\n second\n .\n third\n"
        self.assertEqual(parse(raw)["Description-en"], "first\n second\n .\n third")
        with self.assertRaises(ValueError):
            parse(" orphan")

    def test_constraints(self):
        self.assertEqual(
            list(targets("a:any (>= 1.4) | bb, c++-d:amd64 (<< 3.1), x.y")),
            ["a", "bb", "c++-d", "x.y"],
        )
        with self.assertRaises(ValueError):
            list(targets("bad input"))

    def test_edges_and_scopes(self):
        rows = [
            row("x", "y, y (>= 1) | virtual"),
            row("x", "z", "2"),
            row("y"),
            row("z"),
        ]
        names, adj, missing = graph(rows)
        self.assertEqual(names, ["x", "y", "z"])
        self.assertEqual(adj.nnz, 2)
        self.assertEqual(missing, 1)
        self.assertEqual(adj[1, 0], 0)
        _, extra, _ = graph(rows, {("y", "1", "amd64"): ["x"]})
        self.assertEqual(extra.nnz, 3)
        self.assertEqual(extra[1, 0], 1)
        vectors = role_vectors(extra)
        self.assertEqual(vectors.shape, (3, 374))
        np.testing.assert_allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-6)

    def test_no_resolved_edges(self):
        names, adj, missing = graph([row("y", "absent")])
        self.assertEqual((names, adj.nnz, missing), (["y"], 0, 1))

    def test_alternatives(self):
        key = {"hops": 2, "source": "a", "target": "c"}
        labels = defaultdict(set)
        for m in ("b", "d"):
            labels["a", m].add("Depends")
            labels[m, "c"].add("Suggests")
        fields = ["Depends", "Suggests"]
        self.assertTrue(score(key, ["a", "b", "c"], fields, labels))
        self.assertTrue(score(key, ["a", "d", "c"], fields, labels))
        self.assertFalse(score(key, ["a", "d", "c"], fields[::-1], labels))
        self.assertFalse(score(key, ["a", "b", "b", "c"], fields, labels))
        self.assertFalse(score(key, ["a", "x", "c"], fields, labels))

    def test_census(self):
        adj = sparse.diags(np.ones(20), offsets=1, shape=(21, 21), format="csr")
        self.assertEqual(inventory(adj), {"maximum": 20, "pairs_20": 1})
        self.assertEqual(inventory(adj + adj.T), {"maximum": 20, "pairs_20": 2})

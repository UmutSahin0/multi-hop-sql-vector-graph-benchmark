"""Independent checks on development-only fixtures."""

import sqlite3
import tempfile
import unittest
from contextlib import closing
from dataclasses import replace
from pathlib import Path

import networkx as nx
import numpy as np

from archive13 import build
from inspect13 import check_archive, load, profile, text_checks
from language13 import ACTIONS, SIGNALS, SYMPTOMS


class ArchiveReview(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.tree, self.roots, self.docs, self.cases = self.generate(13091)

    def generate(self, seed):
        path = Path(self.folder.name) / f"{seed}.sqlite"
        cases = build(path, seed)
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
            names = {
                r[0]
                for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")
            }
            self.assertEqual(names, {"bulletins", "playbooks", "incidents", "spans"})
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
            return *load(db), cases

    def test_labels_and_insert_order_do_not_change_results(self):
        expected = check_archive(self.tree, self.roots, self.docs, self.cases)
        self.assertEqual(expected["cases"], 120)
        self.assertEqual(expected["wl_exact_candidate_set"], 120)
        self.assertEqual(expected["policy_answer_changes"], 2640)
        other = self.generate(13092)
        self.assertFalse(self.roots & other[1])
        self.assertEqual(expected, check_archive(*other))

    def test_distinguishing_radius_independent_vf2(self):
        graph = nx.DiGraph((n, c) for n in self.tree for c in self.tree[n])
        archive = self.docs[-1]
        for c in self.cases:
            root, action = archive[c.incident]
            self.assertTrue(
                nx.is_isomorphic(
                    nx.ego_graph(graph, c.root, 20), nx.ego_graph(graph, root, 20)
                )
            )
            levels = profile(self.tree, root)[0]
            (foil,) = [
                other
                for other, text in archive.values()
                if text == action
                and root != other
                and profile(self.tree, other)[0] == levels
            ]
            for step in (c.radius - 1, c.radius):
                equal = nx.is_isomorphic(
                    nx.ego_graph(graph, c.root, step), nx.ego_graph(graph, foil, step)
                )
                self.assertEqual(equal, step < c.radius)

    def test_wrong_key_and_radius_fail(self):
        case, *rest = self.cases
        for bad in (
            replace(case, radius=1),
            replace(case, incident=rest[0].incident),
            replace(case, playbook="wrong"),
        ):
            with self.assertRaises(ValueError):
                check_archive(self.tree, self.roots, self.docs, [bad, *rest])

    def test_tied_embeddings_get_no_credit(self):
        result = text_checks(self.docs, lambda prefix, texts: np.ones((len(texts), 1)))[
            "e5"
        ]
        self.assertEqual(result["all_three_out_of_12"], 0)
        self.assertEqual(result["all_three_within_top3_out_of_12"], 0)
        self.assertEqual(result["direct_symptom_to_action_top1_out_of_12"], 0)

    def test_known_alignment_and_direct_bypass(self):
        pairs = SYMPTOMS + SIGNALS + ACTIONS
        index = {t: i for i, pair in enumerate(pairs) for t in pair}
        result = text_checks(
            self.docs,
            lambda prefix, texts: np.eye(len(pairs))[[index[t] for t in texts]],
        )["e5"]
        self.assertEqual(result["all_three_out_of_12"], 12)
        self.assertEqual(result["all_three_within_top3_out_of_12"], 12)
        self.assertEqual(result["direct_symptom_to_action_top1_out_of_12"], 0)

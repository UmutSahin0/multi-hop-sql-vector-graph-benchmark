"""Offline development checks only. No benchmark runner, model API or test split."""

import json
import math
import sqlite3
import tempfile
from collections import Counter, defaultdict, deque
from contextlib import closing
from functools import cache
from pathlib import Path

from archive13 import RADII, build
from language13 import ACTIONS, SIGNALS, SYMPTOMS

MODEL = "intfloat/multilingual-e5-small"
REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def load(db):
    """Build graph and text collections from the read-only raw store only."""
    edges = defaultdict(list)
    roots = set()
    for node, parent in db.execute("SELECT id, parent FROM spans"):
        edges[node]
        if parent is None:
            roots.add(node)
        else:
            edges[parent].append(node)
    collections = [
        {
            key: (first, second)
            for key, first, second in db.execute(f"SELECT * FROM {table}")
        }
        for table in ("bulletins", "playbooks", "incidents")
    ]
    return edges, roots, collections


def profile(tree, root):
    """Unordered, level-specific counts. Do not use these to rank candidates."""
    queue = deque([(root, 0)])
    levels = Counter()
    seen = set()
    while queue:
        node, depth = queue.popleft()
        require(node not in seen, "cycle or shared child")
        seen.add(node)
        levels[depth, len(tree[node])] += 1
        queue.extend((c, depth + 1) for c in tree[node])
    return levels, seen


def rooted_codes(tree):
    # Exact rooted tree isomorphism by nested tuples, ignoring sibling order.
    @cache
    def signature(node, depth):
        return (
            tuple(sorted(signature(c, depth - 1) for c in tree[node])) if depth else ()
        )

    return signature


def wl_vectors(tree, roots):
    """Sparse one-hot directed WL root colors, concatenated across radii.

    Intern across the whole archive at each iteration. No initial degree,
    identifier, answer key, graph-wide pooling or semantic features.
    """
    colors = dict.fromkeys(tree, 0)
    vectors = {node: set() for node in roots}
    for step in range(1, max(RADII) + 1):
        vocabulary = {}
        updated = {}
        for node, children in tree.items():
            label = colors[node], tuple(sorted(colors[c] for c in children))
            updated[node] = vocabulary.setdefault(label, len(vocabulary))
        colors = updated
        for node in roots:
            vectors[node].add((step, colors[node]))
    return vectors


def cosine(x, y):
    return len(x & y) / math.sqrt(len(x) * len(y))


def check_archive(tree, roots, docs, cases):
    bulletins, playbooks, incidents = docs
    require(len(cases) == len(SYMPTOMS) * len(RADII) * 2, "incomplete development grid")
    require(len(bulletins) == len(playbooks) == len(SYMPTOMS), "text collection size")
    require(len(incidents) == len(cases), "archive size")
    require(len({c.incident for c in cases}) == len(cases), "reused incident")
    require(len(roots) == 2 * len(cases), "root count")
    require(
        roots == {c.root for c in cases} | {r for r, _ in incidents.values()},
        "root leakage",
    )
    require(
        len(set(tree) | set(bulletins) | set(playbooks) | set(incidents))
        == len(tree) + len(bulletins) + len(playbooks) + len(incidents),
        "identifier collision",
    )
    require(
        Counter((c.report, c.radius) for c in cases)
        == Counter({(q, r): 2 for q, _ in SYMPTOMS for r in RADII}),
        "unbalanced cases",
    )
    profiles = {}
    all_nodes = set()
    for root in roots:
        levels, nodes = profile(tree, root)
        require(len(nodes) == 26 and not nodes & all_nodes, "trace size or reuse")
        all_nodes.update(nodes)
        profiles[root] = levels
    require(set(tree) == all_nodes, "unreachable spans")
    code = rooted_codes(tree)
    vectors = wl_vectors(tree, roots)
    full = max(RADII)
    lookup = defaultdict(list)
    for ref, (root, remedy) in incidents.items():
        lookup[remedy, code(root, full)].append(ref)
    require(all(len(rows) == 1 for rows in lookup.values()), "ambiguous full answer")
    alarms = {value: k for k, (value, _) in playbooks.items()}
    symptoms = {value: k for k, (value, _) in bulletins.items()}
    report = Counter()
    for c in cases:
        # Independent semantic dictionary used by the evaluator, never sent to a retriever.
        bulletin = symptoms[dict(SYMPTOMS)[c.report]]
        playbook = alarms[dict(SIGNALS)[bulletins[bulletin][1]]]
        remedy = dict(ACTIONS)[playbooks[playbook][1]]
        shape = code(c.root, full)
        require(
            (bulletin, playbook) == (c.bulletin, c.playbook), "semantic key mismatch"
        )
        require(lookup[remedy, shape] == [c.incident], "answer mismatch")
        same_shape = [
            ref for ref, (r, _) in incidents.items() if code(r, full) == shape
        ]
        same_text = [ref for ref, (_, act) in incidents.items() if act == remedy]
        require(
            len(same_shape) == len(ACTIONS) and len(same_text) == len(RADII) * 2,
            "missing crossed alternatives",
        )
        matches = [
            i for i in same_text if profiles[incidents[i][0]] == profiles[c.root]
        ]
        require(len(matches) == 2 and c.incident in matches, "degree shortcut")
        foil = next(i for i in matches if i != c.incident)
        other = incidents[foil][0]
        r = c.radius
        require(
            code(other, r - 1) == code(c.root, r - 1)
            and code(other, r) != code(c.root, r),
            "incorrect minimum distinguishing radius",
        )
        # Move exactly one leaf to a different parent, leaving all span IDs fixed.
        # Candidate pair must exchange answers while the symptom stays fixed.
        changed = rewire(tree, c.root)
        require(
            rooted_codes(changed)(c.root, full) == code(other, full), "rewire failed"
        )
        # Swap outputs between any two bulletins or playbooks, keeping their inputs
        # and incident archive fixed. Both interventions must flip the target.
        for key, (_, signal) in bulletins.items():
            if key != bulletin:
                alternative = alarms[dict(SIGNALS)[signal]]
                action = dict(ACTIONS)[playbooks[alternative][1]]
                require(
                    lookup[action, shape] and c.incident not in lookup[action, shape],
                    "bulletin shortcut",
                )
        for key, (_, action) in playbooks.items():
            if key != playbook:
                answer = lookup[dict(ACTIONS)[action], shape]
                require(answer and c.incident not in answer, "playbook shortcut")
        # Structural search runs over all past incidents, without the remedy filter.
        scores = {
            i: cosine(vectors[c.root], vectors[root])
            for i, (root, _) in incidents.items()
        }
        top = {i for i, score in scores.items() if score == max(scores.values())}
        report["wl_exact_candidate_set"] += top == set(same_shape)
        report["cases"] += 1
        report["rewired_answer_changes"] += 1
        report["policy_answer_changes"] += len(bulletins) + len(playbooks) - 2
    return dict(report)


def rewire(tree, root):
    _, nodes = profile(tree, root)
    # There is one fork whose children have respectively one and two calls.
    (parent,) = [
        n
        for n in nodes
        if n != root and sorted(len(tree[x]) for x in tree[n]) == [1, 2]
    ]
    one, two = sorted(tree[parent], key=lambda n: len(tree[n]))
    (single,) = tree[one]
    if tree[single]:
        source = single
        (dest,) = [x for x in tree[two] if not tree[x]]
    else:
        source, dest = tree[two][0], single
    return {**tree, source: [], dest: tree[source]}


def text_checks(docs, encode):
    """Measure individual joins, then chain predictions with no gold intermediate input."""
    import numpy as np
    from sklearn.feature_extraction.text import TfidfVectorizer

    bulletins, playbooks, incidents = docs
    # Deduplicate repeated mitigation text. One text represents ten different incidents.
    banks = [[first for first, _ in d.values()] for d in (bulletins, playbooks)]
    banks.append(list(dict.fromkeys(m for _, m in incidents.values())))
    questions = [[q for q, _ in pairs] for pairs in (SYMPTOMS, SIGNALS, ACTIONS)]
    require(all(len(set(group)) == 12 for group in banks), "invalid text bank")
    output = {}
    for method in ("tfidf", "e5"):
        predictions = []
        counts = []
        shortlists = []

        def similarities(passages, queries, use_sparse=method == "tfidf"):
            if use_sparse:
                index = TfidfVectorizer(stop_words="english").fit(passages)
                return (
                    index.transform(queries) @ index.transform(passages).T
                ).toarray()
            return encode("query", queries) @ encode("passage", passages).T

        direct = similarities(banks[-1], questions[0])
        shortcut = chained_top3 = 0
        for bank, queries, labels in zip(
            banks, questions, (SYMPTOMS, SIGNALS, ACTIONS), strict=True
        ):
            scores = similarities(bank, queries)
            predicted = {}
            short = {}
            first = top3 = 0
            for q, row in zip(queries, scores, strict=True):
                answer = bank.index(dict(labels)[q])
                # Pessimistic rank at ties. No credit for arbitrary row order.
                rank = int(np.count_nonzero(row >= row[answer] - 1e-6))
                first += rank == 1
                top3 += rank <= 3
                short[q] = {
                    s
                    for s, val in zip(bank, row, strict=True)
                    if np.count_nonzero(row >= val - 1e-6) <= 3
                }
                if np.count_nonzero(row >= max(row) - 1e-6) == 1:
                    predicted[q] = bank[int(np.argmax(row))]
            counts.append({"top1": first, "top3": top3})
            predictions.append(predicted)
            shortlists.append(short)
        chained = 0
        for q, scores in zip(questions[0], direct, strict=True):
            signal = dict(bulletins.values()).get(predictions[0].get(q))
            action = dict(playbooks.values()).get(predictions[1].get(signal))
            chosen = predictions[2].get(action)
            true_signal = dict(bulletins.values())[dict(SYMPTOMS)[q]]
            true_action = dict(playbooks.values())[dict(SIGNALS)[true_signal]]
            remedy = dict(ACTIONS)[true_action]
            shortcut += int(
                np.count_nonzero(scores >= scores[banks[-1].index(remedy)] - 1e-6) == 1
            )
            chained_top3 += (
                dict(SYMPTOMS)[q] in shortlists[0][q]
                and dict(SIGNALS)[true_signal] in shortlists[1][true_signal]
                and remedy in shortlists[2][true_action]
            )
            chained += (signal, action, chosen) == (
                true_signal,
                true_action,
                dict(ACTIONS)[true_action],
            )
        output[method] = {
            "per_stage_out_of_12": counts,
            "all_three_out_of_12": chained,
            "all_three_within_top3_out_of_12": chained_top3,
            "direct_symptom_to_action_top1_out_of_12": shortcut,
        }
    return output


def main():
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(
        MODEL, revision=REVISION, device="cpu", local_files_only=True
    )

    def encode(prefix, values):
        return model.encode(
            [prefix + ": " + v for v in values],
            normalize_embeddings=True,
            show_progress_bar=False,
        )

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "dev.sqlite"
        cases = build(path)
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
            require(
                not db.execute("PRAGMA foreign_key_check").fetchall(),
                "invalid references",
            )
            tree, roots, docs = load(db)
        print(
            json.dumps(
                {
                    "archive": check_archive(tree, roots, docs, cases),
                    "pages_at_24_rows": {
                        "bulletins": math.ceil(len(docs[0]) / 24),
                        "playbooks": math.ceil(len(docs[1]) / 24),
                        "incidents": math.ceil(len(docs[2]) / 24),
                    },
                    "language": text_checks(docs, encode),
                },
                indent=2,
            )
        )


if __name__ == "__main__":
    main()

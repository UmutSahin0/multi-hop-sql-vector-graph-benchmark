"""Audit records, path lengths, alternative answers and local indexes without an LLM."""

import argparse
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from contextlib import closing
from itertools import pairwise

import networkx as nx
import numpy as np
from scipy import sparse
from scipy.sparse.csgraph import breadth_first_order, connected_components

from corpus14 import CACHE, ROOT, SCOPES, catalog, connect, parse, role_vectors, targets
from embed14 import WIDTH


def read(p):
    return json.loads(p.read_text(encoding="utf8"))


def check(ok, message):
    if not ok:
        raise ValueError(message)


def certificates(db):
    labels = defaultdict(set)
    for name, raw in db.execute("SELECT package,raw FROM packages"):
        fields = parse(raw)
        for field in SCOPES["declared"]:
            for dst in targets(fields.get(field, "")):
                labels[name, dst].add(field)
    return labels


def score(item, path, fields, labels):
    """Accept any shortest witnessed path, including equally short alternatives."""
    return (
        isinstance(path, list)
        and isinstance(fields, list)
        and len(fields) == item["hops"]
        and len(path) == len(fields) + 1
        and path[0] == item["source"]
        and path[-1] == item["target"]
        and all(isinstance(x, str) for x in path + fields)
        and all(
            field in labels.get((a, b), ())
            for a, b, field in zip(path[:-1], path[1:], fields, strict=True)
        )
    )


def normalized(text):
    return " " + re.sub("[^a-z0-9]+", " ", text.casefold()).strip() + " "


def mandatory(predecessors, depth, source, target):
    """Internal vertices present in every shortest route, irrespective of tie order."""
    common = {source: set()}
    for v in sorted(depth, key=depth.get):
        if v != source:
            common[v] = set.intersection(*(common[u] | {u} for u in predecessors[v]))
    return common[target] - {source}


def inventory(adj):
    # A predecessor always appears before its child in a breadth-first ordering.
    hist = Counter()
    max_depth = 0
    for i in range(adj.shape[0]):
        order, prior = breadth_first_order(adj, i, directed=True)
        dist = {int(i): 0}
        for v in order[1:].tolist():
            dist[v] = dist[int(prior[v])] + 1
        hist.update(dist.values())
        max_depth = max(max_depth, max(dist.values()))
    return {"maximum": max_depth, "pairs_20": hist[20]}


def text_index(rows):
    meta = read(CACHE / "metadata.json")
    vectors = np.load(CACHE / "passages.npy", mmap_mode="r")
    check(vectors.shape == (len(meta), 384), "passage shape")
    for i in range(0, len(meta), 4096):
        check(
            np.allclose(np.linalg.norm(vectors[i : i + 4096], axis=1), 1, atol=1e-4),
            "invalid text norm",
        )
    last = defaultdict(int)
    for name, version, arch, section, begin, end in meta:
        key = (name, version, arch, section)
        check(begin == last[key] and 0 < end - begin <= WIDTH, "chunk continuity")
        last[key] = end
    check(set(last) == {r[:4] for r in rows}, "incomplete descriptions")
    return len(meta)


def review(census=False):
    for file, expected in read(ROOT / "revision.json").items():
        canonical = json.dumps(read(ROOT / file), sort_keys=True, separators=(",", ":"))
        check(
            hashlib.sha256(canonical.encode()).hexdigest() == expected,
            "data revision mismatch: " + file,
        )
    names = read(CACHE / "names.json")
    with closing(connect()) as db:
        check(
            db.execute("PRAGMA integrity_check").fetchone() == ("ok",),
            "SQLite integrity",
        )
        rows = catalog(db)
        check(
            [
                x[0]
                for x in db.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
                )
            ]
            == ["packages", "translations"],
            "non-native tables",
        )
        check(
            not db.execute(
                "SELECT 1 FROM packages LEFT JOIN translations USING(package,description_md5) WHERE description_en IS NULL LIMIT 1"
            ).fetchone(),
            "missing long description",
        )
        labels = certificates(db)
    ids = {name: i for i, name in enumerate(names)}
    check(names == sorted({r[0] for r in rows}), "node order")
    result = {
        "versions": len(rows),
        "packages": len(names),
        "descriptions": len({r[-1] for r in rows}),
        "pages_of_24_names": math.ceil(len(names) / 24),
        "passages": text_index(rows),
        "scopes": {},
    }
    graphs = {}
    for mode, fields in SCOPES.items():
        adj = sparse.load_npz(CACHE / f"{mode}.npz")
        graphs[mode] = adj
        check(adj.shape == (len(names), len(names)), "graph shape")
        check(
            {(names[i], names[j]) for i, j in zip(*adj.nonzero(), strict=True)}
            == {
                (a, b)
                for (a, b), kinds in labels.items()
                if b in ids and kinds.intersection(fields)
            },
            "raw edges",
        )
        roles = np.load(CACHE / f"{mode}-role.npy", mmap_mode="r")
        check(np.allclose(roles, role_vectors(adj), atol=1e-6), "role index")
        _, components = connected_components(adj, directed=True, connection="strong")
        counts = Counter(components)
        result["scopes"][mode] = {
            "edges": adj.nnz,
            "max_degree": int(np.diff(adj.indptr).max()),
            "largest_scc": max(counts.values()),
            "cyclic_groups": sum(v > 1 for v in counts.values()),
        }
        if census:
            result["scopes"][mode].update(inventory(adj))
    adj = graphs["declared"]
    graph = nx.from_scipy_sparse_array(adj, create_using=nx.DiGraph)
    key = read(ROOT / "key.json")
    prompts = read(ROOT / "questions.json")
    check(
        len(key) == len(prompts) == 60 and set(key) == {q["id"] for q in prompts},
        "incomplete questions",
    )
    check(
        Counter(x["hops"] for x in key.values())
        == Counter({i: 3 for i in range(1, 21)}),
        "balance",
    )
    check(
        len({x[k] for x in key.values() for k in ("source", "target")}) == 120,
        "endpoint reuse",
    )
    multiple = 0
    shared = Counter()
    required = Counter()
    long_required = Counter()
    needs_suggests = 0
    traces = {}
    hidden_ids = []
    for q in prompts:
        item = key[q["id"]]
        a, b = item["source"], item["target"]
        for term in (a, b):
            if normalized(term) in normalized(q["question"]):
                hidden_ids.append(term)
        src, dst = ids[a], ids[b]
        distance = sparse.csgraph.dijkstra(
            adj, directed=True, indices=src, unweighted=True
        )
        check(distance[dst] == item["hops"], "Dijkstra length")
        predecessors, depth = nx.predecessor(
            graph, src, target=None, cutoff=item["hops"], return_seen=True
        )
        check(depth[dst] == item["hops"], "BFS length")
        forced = {names[v] for v in mandatory(predecessors, depth, src, dst)}
        required.update(sorted(forced))
        if item["hops"] >= 16:
            long_required.update(sorted(forced))
        rec_distance = sparse.csgraph.dijkstra(
            graphs["recommended"], directed=True, indices=src, unweighted=True
        )[dst]
        needs_suggests += int(rec_distance > item["hops"])
        ways = {src: 1}
        for v in sorted(depth, key=depth.get):
            if v != src:
                ways[v] = sum(ways[u] for u in predecessors[v])
        multiple += ways[dst] > 1
        path = [names[i] for i in nx.shortest_path(graph, src, dst)]
        fields = [
            next(f for f in SCOPES["declared"] if f in labels[x, y])
            for x, y in pairwise(path)
        ]
        check(score(item, path, fields, labels), "unsupported witness")
        shared.update(path[1:-1])
        traces[q["id"]] = {"path": path, "fields": fields, "shortest_paths": ways[dst]}
    check(not hidden_ids, f"explicit endpoint names {hidden_ids}")
    check(max(long_required.values(), default=0) <= 3, "overused long-path junction")
    result.update(
        questions=len(traces),
        multiple_shortest=multiple,
        distinct_internal=len(shared),
        most_reused_internal=shared.most_common(5),
        mandatory_internal=required.most_common(5),
        mandatory_internal_16_20=long_required.most_common(5),
        needs_suggests_for_shortest=needs_suggests,
    )
    (CACHE / "witnesses.json").write_text(json.dumps(traces, indent=2), encoding="utf8")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--census", action="store_true", help="also enumerate all directed distances"
    )
    args = parser.parse_args()
    print(json.dumps(review(args.census), indent=2))

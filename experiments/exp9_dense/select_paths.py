"""Build and verify the answer key before running any retriever."""

import argparse
import json
import random
import re
from collections import Counter

import networkx as nx
from answer import expected
from archive import HERE, build_graph, load


def select(graph, docs, pdf_ids, *, previous=(), depths=range(15, 0, -1)):
    rng = random.Random(31415)
    good = {
        doc
        for doc, (title, abstract, _) in docs.items()
        if abstract
        and not re.search(
            r"attack|vulnerabil|exploit|cryptanal|password|malware|penetration|denial.of.service",
            title,
            re.IGNORECASE,
        )
    }
    used = Counter(d for c in previous for d in c["path"])
    old_ends = {c["path"][i] for c in previous for i in (0, -1)}
    endpoints = set()
    cases = []
    starts = sorted(good)
    if previous:
        starts = sorted(good.intersection(max(nx.connected_components(graph), key=len)))
    rng.shuffle(starts)
    preferred = {1: "RFC9111", 3: "RFC9112", 5: "RFC9110", 10: "RFC9293", 15: "RFC9051"}
    for hops in depths:
        for j in range(4):
            forced = preferred.get(hops) if j == 0 else None
            choices = []
            for src in [forced] if forced else rng.sample(starts, len(starts) if previous else 950):
                if src in endpoints or (src in pdf_ids and not forced):
                    continue
                paths = nx.single_source_shortest_path(graph, src, cutoff=hops - 1)
                for dst, path in paths.items():
                    if (
                        len(path) != hops
                        or dst in endpoints
                        or (dst in pdf_ids and dst != src)
                        or not good.issuperset(path)
                    ):
                        continue
                    if len({docs[d][0].lower() for d in path}) != hops:
                        continue
                    if any(
                        sum(len(paths.get(n, ())) == i for n in graph[doc]) > 1
                        for i, doc in enumerate(path[1:], 1)
                    ):
                        continue
                    penalty = sum(used[d] for d in path)
                    penalty += 20 * len({src, dst} & old_ends)
                    if set(path) & pdf_ids:
                        penalty -= 2
                    choices.append((penalty, rng.random(), path))
                    if len(choices) >= 150:
                        break
                if len(choices) >= 150:
                    break
            if not choices:
                raise ValueError((hops, j, forced))
            path = min(choices)[2]
            cases.append({"id": f"R{hops:02}-{j + 1}", "hops": hops, "path": path})
            endpoints.update([path[0], path[-1]])
            used.update(path)
    return sorted(cases, key=lambda c: c["id"])


def verify(graph, cases, depths=range(1, 16)):
    assert Counter(c["hops"] for c in cases) == dict.fromkeys(depths, 4)
    assert len({c["id"] for c in cases}) == len(cases)
    for case in cases:
        path = case["path"]
        assert len(path) == case["hops"] == len(set(path))
        assert list(nx.all_shortest_paths(graph, path[0], path[-1])) == [path]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--long", action="store_true")
    args = parser.parse_args()
    db, records = load()
    graph = build_graph(records)
    previous = json.loads((HERE / "key.json").read_text(encoding="utf8")) if args.long else []
    depths = range(20, 15, -1) if args.long else range(15, 0, -1)
    cases = select(
        graph,
        records,
        {r[0] for r in db.execute("SELECT id FROM files")},
        previous=previous,
        depths=depths,
    )
    verify(graph, cases, depths)
    for case in cases:
        case["answer"] = expected(case["path"], records)
    print(len({d for c in cases for d in c["path"]}), "unique documents")
    target = HERE / ("key_long.json" if args.long else "key.json")
    target.write_text(json.dumps(cases, indent=2) + "\n", encoding="utf8")

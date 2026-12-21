"""Paired search over RFC clues. No answer key is passed to rankers."""

import json
import random
import time

from archive import FIELDS, HERE, build_graph, load, parse, snippets
from search import TOP, Search, embedder, vectors
from topology import NodeSearch

PRIMARY = ("sql", "vector", "graph", "graph_embedding")
CONTROLS = ("sql_dense", "lex_graph", "one_dense", "many_dense")


def combine(first, second, weight):
    scores = {k: 1 / (4 + i) for i, k in enumerate(first)}
    for i, k in enumerate(second):
        scores[k] = scores.get(k, 0) + weight / (4 + i)
    return {k: first.get(k, second.get(k)) for k in sorted(scores, key=scores.get, reverse=True)[:TOP]}


def chain(groups, adjacent):
    # Beam of one best prefix per final document. Keep partial answers on gaps.
    beam = {None: (0, [])}
    for group in groups:
        neighbors = adjacent(list(group))
        next_beam = {}
        for rank, doc in enumerate(group):
            candidates = [
                (score + 4 / (rank + 4) + int(last in neighbors[doc]), path + [doc])
                for last, (score, path) in beam.items()
                if doc not in path
            ]
            if candidates:
                next_beam[doc] = max(candidates, key=lambda x: x[0])
        if not next_beam:
            score, path = max(beam.values(), key=lambda x: x[0])
            next_beam[None] = (score, path + [None])
        beam = next_beam
    return max(beam.values(), key=lambda x: x[0])[1]


def xml_links(raw):
    links = parse(raw)[3]
    return json.dumps([k for field in FIELDS for k in links[field]])


def sql_neighbors(db, ids):
    if not ids:
        return {}
    marks = ",".join("?" for _ in ids)
    rows = db.execute(f"SELECT id, raw_links(xml) FROM publications WHERE id IN ({marks})", ids)
    return {doc: set(json.loads(links)) for doc, links in rows}


class Experiment:
    def __init__(self, db, records, index):
        self.db = db
        db.create_function("raw_links", 1, xml_links, deterministic=True)
        self.graph = build_graph(records)
        self.nodes = NodeSearch(self.graph, index.q)
        self.index = index

    def retrieve(self, method, hints):
        if method not in PRIMARY + CONTROLS:
            raise ValueError(method)
        text_queries = node_queries = 0
        if method in {"sql", "lex_graph"}:
            groups = self.index.lexical(hints)
        elif method in {"one_dense", "many_dense"}:
            lexical = self.index.lexical(hints)
            queries = [" ".join(hints)] if method == "one_dense" else hints
            dense = self.index.dense(queries)
            text_queries = len(queries)
            groups = [combine(group, dense[i % len(dense)], 1.0) for i, group in enumerate(lexical)]
        else:
            groups = self.index.dense(hints)
            text_queries = len(hints)
            if method == "graph_embedding":
                expanded = [self.nodes.neighbors(groups, i, TOP) for i in range(len(groups))]
                node_queries = sum(bool(group) for group in expanded)
                groups = [combine(g, x, 0.6) for g, x in zip(groups, expanded, strict=True)]
        if method == "vector":
            path = [next(iter(g), None) for g in groups]
        elif method in {"sql", "sql_dense"}:
            path = chain(groups, lambda ids: sql_neighbors(self.db, ids))
        else:
            path = chain(groups, lambda ids: {k: self.graph[k] for k in ids})
        return {
            "path": path,
            "pages": [g.get(d) for g, d in zip(groups, path, strict=True)],
            "text_queries": text_queries,
            "node_queries": node_queries,
        }


def benchmark(out, *, long=False):
    if out.exists():
        raise FileExistsError(out)
    db, records = load()
    rows = list(snippets(db, records))
    encoder = embedder()
    values = vectors(encoder, rows)
    cases = json.loads(
        (HERE / ("questions_long.json" if long else "questions.json")).read_text(encoding="utf8")
    )
    rng = random.Random(97)
    rng.shuffle(cases)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("x", encoding="utf8") as file:
        for pdf in [True] if long else [True, False]:
            # Only rebuild the text indexes for the paired PDF ablation.
            if not pdf:
                db.execute("PRAGMA query_only=OFF")
                db.execute("DROP TABLE temp.search")
                db.execute("PRAGMA query_only=ON")
            size = len(rows) if pdf else len(records)
            index = Search(db, rows[:size], encoder, values[:size])
            experiment = Experiment(db, records, index)
            methods = PRIMARY + CONTROLS if pdf else PRIMARY
            for method in methods:
                experiment.retrieve(method, ["Internet mail", "address format"])
            for case in cases:
                for lang in ["en"] if long else rng.sample(["tr", "en"], 2):
                    for method in rng.sample(methods, len(methods)):
                        start = time.perf_counter()
                        result = experiment.retrieve(method, case[lang])
                        ms = (time.perf_counter() - start) * 1000
                        row = dict(
                            id=case["id"],
                            lang=lang,
                            method=method,
                            pdf=pdf,
                            retrieval_ms=round(ms, 4),
                            **result,
                        )
                        print(json.dumps(row, separators=(",", ":")), file=file, flush=True)
                print(pdf, case["id"], flush=True)
            index.q.close()
    db.close()

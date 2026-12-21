"""Single-question RFC replacement lookup. No paid APIs."""

import argparse
import json
import os
import random
import re
import sys
import time
from pathlib import Path

from protocol import HERE, METHODS, MODES, dates

sys.path.insert(1, str(HERE.parent / "exp9_dense"))


def parse_question(question):
    """Parse the visible citation only. No access to the evaluation case."""
    m = re.search(r"\bRFC (\d+)\?", question)
    if m:
        return "RFC" + m[1], None, None
    m = re.search(r"the ([A-Z][a-z]+ \d{4}) memo on (.+?)\?", question)
    if not m:
        raise ValueError("Expected a citation or a dated topic")
    return None, m[1], m[2]


def walk(start, lookup):
    path = []
    while start:
        if start in path:
            return path, "cycle"
        children = lookup(start)
        if children is None:
            return path, "missing"
        path.append(start)
        if len(children) > 1:
            return path, "branch"
        if not children:
            return path, "terminal"
        start = children[0]
    return path, "unresolved"


class Engine:
    def __init__(self, db, records):
        import networkx as nx
        from archive import build_graph, parse, snippets
        from search import Search, embedder, vectors
        from topology import NodeSearch

        self.db = db
        self.date = dates(db)
        self.ids = set(records)
        self.graph = nx.DiGraph()
        self.graph.add_nodes_from(records)
        self.graph.add_edges_from(
            (old, new)
            for new, (_, _, links) in records.items()
            for old in links["obsoletes"]
            if old in records
        )
        rows = list(snippets(db, records))
        self.points = {doc: i for i, (doc, page, _) in enumerate(rows) if not page}
        self.encoder = embedder()
        metadata = {
            doc: {"published": self.date[doc], "successors": links["obsoleted-by"]}
            for doc, (_, _, links) in records.items()
        }
        self.search = Search(db, rows, self.encoder, vectors(self.encoder, rows), metadata=metadata)
        self.nodes = NodeSearch(build_graph(records), self.search.q)
        db.create_function("successors", 1, lambda xml: json.dumps(parse(xml)[3]["obsoleted-by"]))
        db.create_function("published", 1, lambda i: self.date[rows[i][0]])

    def lexical(self, date, topic):
        terms = sorted(
            set(re.findall(r"\w{2,}", topic.lower()))
            - {"the", "of", "to", "on", "in", "at", "for", "how", "an", "and", "with", "is"}
        )
        if not terms:
            return None
        matches = self.db.execute(
            "SELECT rowid FROM search WHERE search MATCH ? AND published(rowid)=? ORDER BY rank,rowid LIMIT 1",
            (" OR ".join(f'"{w}"' for w in terms), date),
        ).fetchone()
        return self.search.rows[matches[0]][0] if matches else None

    def semantic(self, date, topic, structural):
        from qdrant_client import models

        query = (
            self.encoder.encode("query: " + topic, normalize_embeddings=True, show_progress_bar=False)
            .astype("float32")
            .tolist()
        )
        filter_by_date = models.Filter(
            must=[models.FieldCondition(key="published", match=models.MatchValue(value=date))]
        )

        def rank(where):
            hits = self.search.q.query_points("texts", query=query, query_filter=where, limit=80).points
            return list(dict.fromkeys(p.payload["doc"] for p in hits))[:20]

        candidates = rank(filter_by_date)
        if not candidates or not structural:
            return next(iter(candidates), None), 1, 0
        # Related editions can support a candidate, but cannot override the date filter.
        seeds = rank(None)
        support = list(self.nodes.neighbors([seeds, []], 1, 20))
        scores = {k: 1 / (4 + i) for i, k in enumerate(candidates)}
        for i, k in enumerate(support):
            if k in scores:
                scores[k] += 0.6 / (4 + i)
        return max(scores, key=scores.get), 2, int(bool(support))

    def next_sql(self, doc):
        row = self.db.execute("SELECT successors(xml) FROM publications WHERE id=?", (doc,)).fetchone()
        return json.loads(row[0]) if row else None

    def next_vector(self, doc):
        if doc not in self.points:
            return None
        hits = self.search.q.retrieve(
            "texts", ids=[self.points[doc]], with_payload=True, with_vectors=False
        )
        return hits[0].payload["successors"] if hits else None

    def next_graph(self, doc):
        return sorted(self.graph.successors(doc)) if doc in self.graph else None

    def resolve(self, method, question):
        start = time.perf_counter()
        doc, date, topic = parse_question(question)
        texts = nodes = 0
        if not doc:
            if method == "sql":
                doc = self.lexical(date, topic)
            else:
                doc, texts, nodes = self.semantic(date, topic, method == "graph_embedding")
        lookup = {
            "sql": self.next_sql,
            "vector": self.next_vector,
            "graph": self.next_graph,
            "graph_embedding": self.next_graph,
        }[method]

        def next_docs(k):
            values = lookup(k)
            if values is None:
                return None
            return [v for v in values if v in self.ids]

        path, status = walk(doc, next_docs)
        return {
            "path": path,
            "status": status,
            "answer": path[-1] if status == "terminal" else None,
            "ms": round((time.perf_counter() - start) * 1000, 5),
            "text_queries": texts,
            "node_queries": nodes,
        }


def run(directory):
    from archive import load
    from threadpoolctl import threadpool_limits

    questions = json.loads((HERE / "questions.json").read_text(encoding="utf8"))
    directory.mkdir(exist_ok=True, parents=True)
    out = directory / "search.jsonl"
    if out.exists():
        raise FileExistsError(out)
    db, records = load()
    with threadpool_limits(limits=4):
        engine = Engine(db, records)
        for m in METHODS:
            engine.resolve(m, "Which RFC ultimately superseded the January 2000 memo on routing?")
        jobs = [(q, m, mode) for q in questions for m in METHODS for mode in MODES]
        random.Random(113).shuffle(jobs)
        with out.open("x", encoding="utf8") as f:
            for i, (q, m, mode) in enumerate(jobs, 1):
                result = engine.resolve(m, q[mode])
                f.write(json.dumps(dict(id=q["id"], method=m, mode=mode, **result)) + "\n")
                if i % 80 == 0:
                    print(i, "/", len(jobs))
        engine.search.q.close()
    db.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", nargs="?", choices=("prepare", "verify", "search", "report"))
    parser.add_argument("--directory", type=Path)
    args = parser.parse_args()
    directory = args.directory or HERE / ("results" if args.action == "report" else "runs")
    if args.action in ("prepare", "verify"):
        from cases import make

        make(args.action == "verify")
    elif args.action == "search":
        os.environ.setdefault("OMP_NUM_THREADS", "4")
        os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
        run(directory)
    elif args.action == "report":
        from metrics import publish

        publish(directory)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()

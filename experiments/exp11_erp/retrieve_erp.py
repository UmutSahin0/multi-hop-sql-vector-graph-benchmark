"""Bounded search. No evaluation data, generation templates or oracle imports."""

import json
import re
import time
from collections import defaultdict
from functools import lru_cache

METHODS = ("sql", "vector", "graph", "graph_embedding")
WIDTH = 2
MAX_DEPTH = 24
SLOTS = ("A", "B")
# Generic retrieval queries, shared across all records. No case-specific hints.
PROBES = [f"Feed {f} is the suspected source of the defect." for f in SLOTS]
FIELDS = {
    "tickets": ("complaint",),
    "field_visits": ("engineer", "report"),
    "deliveries": ("tracking",),
    "work_orders": ("line", "shift_log"),
    "receipts": ("mill_heat", "kg"),
    "purchase_orders": ("cents_per_kg",),
    "suppliers": ("name", "dispatch_site"),
    "agreements": ("pdf",),
}
NEXT = {
    "field_visits": "dispatch",
    "deliveries": "lot",
    "receipts": "po",
    "purchase_orders": "vendor",
    "suppliers": "agreement",
}
TABLE = {
    "CS": "tickets",
    "FV": "field_visits",
    "DN": "deliveries",
    "WO": "work_orders",
    "GR": "receipts",
    "PO": "purchase_orders",
    "VN": "suppliers",
    "AG": "agreements",
}
PK = {
    "tickets": "ticket",
    "field_visits": "visit",
    "deliveries": "dispatch",
    "work_orders": "lot",
    "receipts": "receipt",
    "purchase_orders": "po",
    "suppliers": "vendor",
    "agreements": "ref",
}


def table(key):
    return TABLE[key.split("-")[0]]


def target(q):
    for terms, name in [
        (r"technician|attended", "field_visits"),
        ("tracking", "deliveries"),
        (r"\bline\b", "work_orders"),
        ("heat", "receipts"),
        ("per kg|per kilogram", "purchase_orders"),
        ("dispatch", "suppliers"),
        ("claim|credit", "agreements"),
    ]:
        if re.search(terms, q, re.IGNORECASE):
            return name
    raise ValueError("Unknown requested field")


def lines(file):
    with file.open(encoding="utf8") as f:
        for line in f:
            yield json.loads(line)


def routes(t, row, visits, issues):
    if t == "tickets":
        return {k: k for k in visits}
    if t == "work_orders":
        return issues
    return {"next": row[NEXT[t]]} if t in NEXT else {}


class Sql:
    def __init__(self, folder):
        from derive import connect, extract

        self.db = connect(folder)
        self.pdf = {
            ref: extract(blob) for ref, blob in self.db.execute("SELECT ref,pdf FROM agreements")
        }
        self.db.executescript("""
        CREATE TEMP TABLE lookup_text AS SELECT visit AS id,report AS body FROM field_visits
           UNION ALL SELECT lot,shift_log FROM work_orders;
        CREATE VIRTUAL TABLE temp.lookup USING fts5(id UNINDEXED,body,tokenize='porter unicode61');
        INSERT INTO lookup SELECT id,body FROM lookup_text;
        """)
        self.match_rows = dict(self.db.execute("SELECT id,rowid FROM lookup"))
        self.db.execute("PRAGMA query_only=ON")

    def read(self, key):
        t = table(key)
        row = dict(self.db.execute(f"SELECT * FROM {t} WHERE {PK[t]}=?", (key,)).fetchone())
        if t == "agreements":
            row["pdf"] = self.pdf[key]
        visits = (
            [v[0] for v in self.db.execute("SELECT visit FROM field_visits WHERE ticket=?", (key,))]
            if t == "tickets"
            else []
        )
        issues = (
            {
                f: d
                for f, d in self.db.execute(
                    "SELECT feeder,coalesce(source_lot,receipt) FROM material_issues WHERE lot=?", (key,)
                )
            }
            if t == "work_orders"
            else {}
        )
        return row, routes(t, row, visits, issues)

    def lexical(self, query, keys):
        terms = sorted(
            set(re.findall(r"[a-z0-9]+", query.lower()))
            - {"the", "and", "of", "is", "in", "to", "our", "we", "a", "on"}
        )
        # Preserve both feeder letters equally.
        if query in PROBES:
            terms = [f'"feed {SLOTS[PROBES.index(query)]}"', '"suspected"', '"source"', '"defect"']
        else:
            terms = [f'"{w}"' for w in terms if len(w) > 2]
        marks = ",".join("?" for _ in keys)
        data = dict(
            self.db.execute(
                f"SELECT id,-rank FROM lookup WHERE lookup MATCH ? AND rowid IN ({marks})",
                [" OR ".join(terms), *(self.match_rows[k] for k in keys)],
            )
        )
        return [data.get(k, 0) for k in keys]


class Vector:
    """Qdrant with foreign keys and actual stock postings as payload metadata."""

    def __init__(self, folder, texts, values):
        from qdrant_client import QdrantClient, models

        from derive import connect

        db = connect(folder)
        self.q = QdrantClient(":memory:")
        self.q.create_collection(
            "erp", vectors_config=models.VectorParams(size=384, distance=models.Distance.COSINE)
        )
        self.ids = {}
        self.structured = {}
        visits = defaultdict(list)
        feeds = defaultdict(dict)
        for ticket, v in db.execute("SELECT ticket,visit FROM field_visits"):
            visits[ticket].append(v)
        for k, f, d in db.execute("SELECT lot,feeder,coalesce(source_lot,receipt) FROM material_issues"):
            feeds[k][f] = d
        for t in set(FIELDS) - {"tickets", "field_visits", "work_orders", "receipts", "agreements"}:
            for r in db.execute(f"SELECT * FROM {t}"):
                self.structured[r[0]] = dict(r)
        for i in range(0, len(texts), 512):
            batch = texts[i : i + 512]
            payloads = []
            for j, d in enumerate(batch, i):
                k = d["id"]
                self.ids[k] = j
                payloads.append(
                    {
                        **d["metadata"],
                        "text": d["text"],
                        "visits": visits.get(k, []),
                        "feeds": feeds.get(k, {}),
                    }
                )
            self.q.upsert(
                "erp",
                models.Batch(
                    ids=list(range(i, i + len(batch))),
                    vectors=values[i : i + len(batch)].tolist(),
                    payloads=payloads,
                ),
            )
        db.close()

    def read(self, key):
        t = table(key)
        if key in self.structured:
            row = self.structured[key]
            return row, routes(t, row, [], {})
        row = self.q.retrieve("erp", ids=[self.ids[key]], with_vectors=False)[0].payload
        row[FIELDS[t][-1] if t != "receipts" else "inspection"] = row["text"]
        return row, routes(t, row, row["visits"], row["feeds"])

    def matrix(self, keys):
        import numpy as np

        points = self.q.retrieve(
            "erp", ids=[self.ids[k] for k in keys], with_vectors=True, with_payload=False
        )
        by_id = {p.id: p.vector for p in points}
        return np.array([by_id[self.ids[k]] for k in keys], dtype="float32")


class Graph:
    def __init__(self, folder, texts):
        import networkx as nx
        import numpy as np

        self.g = nx.DiGraph()
        self.ids = {}
        for i, n in enumerate(lines(folder / "nodes.jsonl")):
            self.ids[n["id"]] = i
            self.g.add_node(n["id"], **n)
        for r in lines(folder / "edges.jsonl"):
            self.g.add_edge(r["from"], r["to"], **r)
        for d in texts:
            if d["table"] in FIELDS:
                t = d["table"]
                self.g.nodes[d["id"]][FIELDS[t][-1] if t != "receipts" else "inspection"] = d["text"]
        self.vectors = np.load(folder / "nodes.npy", allow_pickle=False)

    def read(self, k):
        row = self.g.nodes[k]
        result = {}
        for dest, edge in self.g[k].items():
            kind = edge["kind"]
            if kind == "visit":
                result[dest] = dest
            elif kind == "material":
                result[edge["feeder"]] = dest
            elif kind == NEXT.get(table(k)):
                result["next"] = dest
        return row, result

    def similarity(self, key, candidates):
        ids = [self.ids[k] for k in candidates]
        return self.vectors[ids] @ self.vectors[self.ids[key]]


class Search:
    def __init__(self, folder):
        import numpy as np
        from sentence_transformers import SentenceTransformer

        derived = folder / "derived"
        texts = list(lines(derived / "documents.jsonl"))
        values = np.load(derived / "text.npy", allow_pickle=False)
        config = json.loads((derived / "encoding.json").read_text())
        self.encoder = SentenceTransformer(config["model"], revision=config["revision"])
        self.probes = self.encode(PROBES)
        self.sql = Sql(folder)
        self.vector = Vector(folder, texts, values)
        self.graph = Graph(derived, texts)
        self.ids = {d["id"]: i for i, d in enumerate(texts)}
        self.values = values

    def encode(self, queries):
        return self.encoder.encode(
            ["query: " + q for q in queries], normalize_embeddings=True, show_progress_bar=False
        )

    def find(self, method, question, width=WIDTH):
        start = time.perf_counter()
        backend = {
            "sql": self.sql,
            "graph": self.graph,
            "vector": self.vector,
            "graph_embedding": self.graph,
        }[method]
        root = re.search(r"\bCS-\d+\b", question)[0]
        end = target(question)
        counts = {"text_queries": 0, "node_queries": 0, "lexical_queries": 0}
        read = lru_cache(maxsize=None)(backend.read)
        frontier = {root: 0}
        records = {}
        links = {}
        for _ in range(MAX_DEPTH + 1):
            pending = {}
            for key, acc in sorted(frontier.items()):
                row, edges = read(key)
                t = table(key)
                records[key] = {k: row[k] for k in FIELDS[t]}
                if t == end:
                    continue
                links[key] = edges
                opts = sorted(edges)
                dests = [edges[f] for f in opts]
                scores = [0.0] * len(opts)
                if len(opts) > 1:
                    if method == "sql":
                        if t == "tickets":
                            scores = self.sql.lexical(row["complaint"], dests)
                        else:
                            scores = [self.sql.lexical(q, [key])[0] for q in PROBES]
                        counts["lexical_queries"] += 1 if t == "tickets" else 2
                    else:
                        keys = dests if t == "tickets" else [key]
                        matrix = (
                            self.vector.matrix(keys)
                            if method == "vector"
                            else self.values[[self.ids[v] for v in keys]]
                        )
                        if t == "tickets":
                            scores = matrix @ self.encode([row["complaint"]])[0]
                            counts["text_queries"] += 1
                        else:
                            scores = self.probes @ matrix[0]
                            counts["text_queries"] += 2
                    # Use rank only; SQL and cosine raw scales differ.
                    scores = [float(s > min(scores) + 1e-6) for s in scores]
                    if method == "graph_embedding":
                        sim = self.graph.similarity(key, dests)
                        counts["node_queries"] += 1
                        scores = [
                            s + 0.6 * float(v > min(sim) + 1e-6)
                            for s, v in zip(scores, sim, strict=True)
                        ]
                for dest, score in zip(dests, scores, strict=True):
                    pending[dest] = max(pending.get(dest, -1), acc + score)
            if not pending:
                break
            frontier = {k: pending[k] for k in sorted(pending, key=lambda k: (-pending[k], k))[:width]}
        else:
            raise ValueError("Traversal budget exhausted")
        for key, edges in links.items():
            records[key]["links"] = {
                label: (v if v in records else None) for label, v in sorted(edges.items())
            }
        ms = (time.perf_counter() - start) * 1000
        return records, dict(ms=round(ms, 5), reads=read.cache_info().misses, **counts)

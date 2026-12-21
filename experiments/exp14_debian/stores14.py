"""Isolated catalog search and on-demand directed path retrieval. No answer keys."""

import json
import os
import re
import threading
from collections import defaultdict
from contextlib import closing

import numpy as np
from scipy import sparse
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

from corpus14 import CACHE, SCOPES, catalog, connect, parse, targets
from embed14 import MODEL, REV

METHODS = ("sql", "vector", "graph", "graph_embedding")
FIELDS = SCOPES["declared"]
TOP = 6


def tool(name, description, props):
    return {
        "name": name,
        "description": description,
        "input_schema": {
            "type": "object",
            "properties": {k: {"type": "string"} for k in props},
            "required": list(props),
            "additionalProperties": False,
        },
    }


def links(fields, index):
    result = {}
    for k in FIELDS:
        for name in targets(fields.get(k, "")):
            if name in index:
                result.setdefault(index[name], k)
    return result


def walk(src, dst, outgoing, features=None):
    """Exact BFS. Similarity orders only the nodes at the same distance."""
    parent = {src: None}
    front = [src]
    expanded = comparisons = layers = 0
    while front:
        if features is not None and len(front) > 1:
            sims = features[front] @ features[dst]
            comparisons += len(front)
            layers += 1
            front = [front[i] for i in np.argsort(-sims, kind="stable")]
        nxt = []
        for u in front:
            expanded += 1
            for v, field in outgoing(u):
                if v in parent:
                    continue
                parent[v] = (u, field)
                if v == dst:
                    path = [dst]
                    labels = []
                    while path[-1] != src:
                        x, tag = parent[path[-1]]
                        labels.append(tag)
                        path.append(x)
                    return path[::-1], labels[::-1], expanded, layers, comparisons
                nxt.append(v)
        front = sorted(nxt)
    return [], [], expanded, layers, comparisons


class Stores:
    def __init__(self):
        os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
        import torch
        from transformers import AutoModel, AutoTokenizer

        torch.set_num_threads(2)
        self.lock = threading.Lock()
        self.tokenizer = AutoTokenizer.from_pretrained(
            MODEL, revision=REV, local_files_only=True
        )
        self.model = AutoModel.from_pretrained(
            MODEL, revision=REV, local_files_only=True
        ).eval()
        self.names = json.loads((CACHE / "names.json").read_text())
        self.index = {n: i for i, n in enumerate(self.names)}
        self.graph = sparse.load_npz(CACHE / "declared.npz")
        self.roles = np.load(CACHE / "declared-role.npy", mmap_mode="r")
        self.text = np.load(CACHE / "passages.npy", mmap_mode="r")
        self.metadata = json.loads((CACHE / "metadata.json").read_text())
        self.doc_ids = np.array([self.index[m[0]] for m in self.metadata])
        pooled = np.zeros((len(self.names), self.text.shape[1]), dtype=np.float32)
        np.add.at(pooled, self.doc_ids, self.text)
        self.mean = normalize(pooled)
        self.records = defaultdict(list)
        self.tags = [{} for _ in self.names]
        with closing(connect()) as db:
            rows = catalog(db)
            for name, raw in db.execute(
                "SELECT package,raw FROM packages ORDER BY package,version,arch"
            ):
                src = self.index[name]
                fields = parse(raw)
                metadata = {k: fields[k] for k in FIELDS if k in fields}
                self.records[src].append(metadata)
                self.tags[src].update(links(metadata, self.index))
        self.docs = {rec[0]: rec[-1] for rec in rows}
        self.terms = TfidfVectorizer(
            stop_words="english",
            strip_accents="unicode",
            sublinear_tf=True,
            dtype=np.float32,
        )
        self.matrix = self.terms.fit_transform(
            [name + " " + self.docs[name] for name in self.names]
        )
        self.embed("package catalog")

    def embed(self, text):
        import torch

        with self.lock, torch.inference_mode():
            encoded = self.tokenizer(
                "query: " + text, return_tensors="pt", truncation=True, max_length=384
            )
            x = self.model(**encoded).last_hidden_state.mean(1)
            return torch.nn.functional.normalize(x)[0].numpy()

    def search(self, method, text):
        if method == "vector":
            scores = np.full(len(self.names), -np.inf, dtype=np.float32)
            np.maximum.at(scores, self.doc_ids, self.text @ self.embed(text))
        elif method == "sql":
            terms = list(
                dict.fromkeys(
                    w for w in re.findall("[a-z0-9]+", text.lower()) if len(w) > 1
                )
            )[:12]
            if not terms:
                return []
            term_sql = " + ".join(
                [
                    "(3*(instr(lower(package),?)>0) + 2*(instr(lower(summary),?)>0) + (instr(lower(description_en),?)>0))"
                ]
                * len(terms)
            )
            params = [w for w in terms for _ in range(3)]
            with closing(connect()) as db:
                return [
                    name
                    for name, rank in db.execute(
                        f"SELECT package, {term_sql} AS weight FROM packages JOIN translations USING(package,description_md5) ORDER BY weight DESC, package LIMIT ?",
                        [*params, TOP],
                    )
                    if rank > 0
                ]
        else:
            scores = (self.matrix @ self.terms.transform([text]).T).toarray().ravel()
        return [
            self.names[i]
            for i in np.argsort(-scores, kind="stable")[:TOP]
            if scores[i] > 0
        ]

    def route(self, method, source, target):
        src, dst = self.index[source], self.index[target]
        if method == "sql":
            with closing(connect()) as db:

                def sql_out(u):
                    data = {}
                    for (raw,) in db.execute(
                        "SELECT raw FROM packages WHERE package=? ORDER BY version,arch",
                        (self.names[u],),
                    ):
                        data.update(links(parse(raw), self.index))
                    return sorted(data.items())

                return walk(src, dst, sql_out)
        if method == "vector":

            def vector_out(u):
                data = {}
                for fields in self.records[u]:
                    data.update(links(fields, self.index))
                return sorted(data.items())

            return walk(src, dst, vector_out, self.mean)

        def graph_out(u):
            lo, hi = self.graph.indptr[u : u + 2]
            return ((int(v), self.tags[u][v]) for v in self.graph.indices[lo:hi])

        return walk(
            src, dst, graph_out, self.roles if method == "graph_embedding" else None
        )

    def tools(self, method):
        if method not in METHODS:
            raise ValueError(method)
        return [
            tool(
                "search",
                "Find up to six packages by description. Use separate queries for the two endpoints.",
                ["query"],
            ),
            tool(
                "route",
                "Get a shortest directed path with field citations between two exact package names found by search.",
                ["source", "target"],
            ),
        ]

    def help(self, method):
        return {
            "sql": "Search ranks word substrings in SQLite package names, summaries and descriptions. Use distinctive terms.",
            "vector": "Search uses semantic similarity of descriptions. Use a natural-language phrase.",
            "graph": "Search uses TF-IDF words over graph node names and descriptions. Use distinctive terms.",
            "graph_embedding": "Search uses TF-IDF words over graph node names and descriptions. Use distinctive terms.",
        }[method]


class Session:
    """Only candidates actually returned by this session can be routed."""

    def __init__(self, store):
        self.store = store
        self.tools = store.tools
        self.help = store.help
        self.found = set()
        self.metrics = []

    def call(self, method, name, args):
        if name == "search":
            text = args.get("query")
            if not isinstance(text, str) or not text.strip() or len(text) > 350:
                raise ValueError("Use 1 to 350 characters")
            names = self.store.search(method, text)
            self.found.update(names)
            self.metrics.append({"tool": "search", "count": len(names)})
            return [
                {"id": p, "description": " ".join(self.store.docs[p].split())[:250]}
                for p in names
            ]
        a, b = args.get("source"), args.get("target")
        if (
            name != "route"
            or not isinstance(a, str)
            or not isinstance(b, str)
            or a == b
            or a not in self.found
            or b not in self.found
        ):
            raise ValueError(
                "Choose two distinct package names from your search results"
            )
        path, fields, expanded, layers, compared = self.store.route(method, a, b)
        self.metrics.append(
            {
                "tool": "route",
                "expanded": expanded,
                "layers": layers,
                "compared": compared,
            }
        )
        return [
            {
                "id": f"route/{a}/{b}",
                "path": [self.store.names[i] for i in path],
                "fields": fields,
            }
        ]

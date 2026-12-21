"""Structure-only vectors. No text, titles, prompts or answer paths in the projection."""

import networkx as nx
import numpy as np
from qdrant_client import models
from scipy.sparse import diags
from sklearn.preprocessing import normalize


def project(graph, dims=256):
    nodes = sorted(n for n, degree in graph.degree if degree)
    adj = nx.to_scipy_sparse_array(graph, nodelist=nodes, dtype=np.float32)
    transition = diags(1 / adj.sum(axis=1)) @ adj
    signal = np.random.default_rng(2709).standard_normal((len(nodes), dims), dtype=np.float32)
    result = 0.5 * normalize(signal)
    for weight in (1, 0.5, 0.25):
        signal = transition @ signal
        result += weight * normalize(signal)
    return nodes, normalize(result)


class NodeSearch:
    def __init__(self, graph, qdrant):
        self.db = qdrant
        self.ids, self.values = project(graph)
        self.index = {key: i for i, key in enumerate(self.ids)}
        self.db.create_collection(
            "nodes",
            vectors_config=models.VectorParams(
                size=self.values.shape[1], distance=models.Distance.COSINE
            ),
        )
        self.db.upsert(
            "nodes",
            models.Batch(
                ids=list(range(len(self.ids))),
                vectors=self.values.tolist(),
                payloads=[{"doc": key} for key in self.ids],
            ),
        )

    def neighbors(self, ranks, pos, limit):
        # The adjacent clues supply seed nodes, never the ground-truth path.
        weights = [
            (self.values[self.index[k]], 1 / (i + 1))
            for j in (pos - 1, pos + 1)
            if 0 <= j < len(ranks)
            for i, k in enumerate(list(ranks[j])[:3])
            if k in self.index
        ]
        if not weights:
            return {}
        query = sum(v * w for v, w in weights)
        hits = self.db.query_points("nodes", query=query.tolist(), limit=limit).points
        return {p.payload["doc"]: 0 for p in hits}

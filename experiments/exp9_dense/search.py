"""Independent lexical and multilingual dense indexes over the same SQLite material."""

import hashlib
import json
import re

import numpy as np
from archive import CACHE
from qdrant_client import QdrantClient, models
from sentence_transformers import SentenceTransformer

MODEL = "intfloat/multilingual-e5-small"
REV = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
TOP = 20


def embedder():
    import torch

    encoder = SentenceTransformer(MODEL, revision=REV)
    if torch.cuda.is_available():
        encoder.half()
    return encoder


def vectors(encoder, rows):
    data = json.dumps([MODEL, REV, rows]).encode()
    path = CACHE / (hashlib.sha256(data).hexdigest() + ".npy")
    if not path.exists():
        values = encoder.encode(
            ["passage: " + body for _, _, body in rows],
            batch_size=48,
            show_progress_bar=False,
            normalize_embeddings=True,
        ).astype("float32")
        np.save(path, values)
    return np.load(path, allow_pickle=False)


def distinct(pairs, k):
    found = {}
    for doc, page in pairs:
        found.setdefault(doc, page)
        if len(found) == k:
            break
    return found


class Search:
    def __init__(self, db, rows, encoder, embeddings, *, metadata=None):
        self.db, self.rows, self.encoder = db, rows, encoder
        self.q = QdrantClient(":memory:")
        self.q.create_collection(
            "texts",
            vectors_config=models.VectorParams(
                size=embeddings.shape[1], distance=models.Distance.COSINE
            ),
        )
        for start in range(0, len(rows), 500):
            batch = rows[start : start + 500]
            self.q.upsert(
                "texts",
                models.Batch(
                    ids=list(range(start, start + len(batch))),
                    vectors=embeddings[start : start + len(batch)].tolist(),
                    payloads=[
                        {"doc": d, "page": page, **(metadata[d] if metadata else {})}
                        for d, page, _ in batch
                    ],
                ),
            )
        db.execute("PRAGMA query_only=OFF")
        db.execute(
            "CREATE VIRTUAL TABLE temp.search USING fts5(text, content='', tokenize='porter unicode61')"
        )
        db.executemany(
            "INSERT INTO search(rowid,text) VALUES(?,?)", ((i, t) for i, (_, _, t) in enumerate(rows))
        )
        db.commit()
        db.execute("PRAGMA query_only=ON")

    def lexical(self, hints):
        groups = []
        for hint in hints:
            terms = sorted(
                set(re.findall(r"\w{3,}", hint.lower()))
                - {"the", "are", "for", "and", "with", "from", "that", "için", "ile", "bir"}
            )
            if not terms:
                groups.append({})
                continue
            match = " OR ".join(f'"{w}"' for w in terms)
            matches = self.db.execute(
                "SELECT rowid FROM search WHERE search MATCH ? ORDER BY rank,rowid", (match,)
            )
            groups.append(distinct((self.rows[i][:2] for (i,) in matches), TOP))
        return groups

    def dense(self, hints):
        vecs = self.encoder.encode(
            ["query: " + h for h in hints], normalize_embeddings=True, show_progress_bar=False
        )
        groups = []
        for v in vecs:
            hits = self.q.query_points(
                "texts", query=v.astype("float32").tolist(), limit=TOP * 4, with_payload=True
            ).points
            groups.append(distinct(((p.payload["doc"], p.payload["page"]) for p in hits), TOP))
        return groups

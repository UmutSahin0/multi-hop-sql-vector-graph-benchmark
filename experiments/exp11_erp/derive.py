"""Derive retrieval assets exclusively from the read-only operational database."""

import io
import json
import sqlite3

import networkx as nx
from pypdf import PdfReader

TEXT = {
    "tickets": "complaint",
    "field_visits": "report",
    "receipts": "inspection",
    "work_orders": "shift_log",
    "correspondence": "body",
    "agreements": "pdf",
    "supplier_audits": "pdf",
}


def connect(folder):
    db = sqlite3.connect((folder / "erp.sqlite").resolve().as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    return db


def extract(blob):
    return "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(blob)).pages)


def materialize(db):
    graph = nx.DiGraph()
    docs = []
    for (table,) in db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"):
        if table == "material_issues":
            continue
        keys = {r["from"] for r in db.execute(f"PRAGMA foreign_key_list({table})")}
        for row in db.execute(f"SELECT * FROM {table} ORDER BY 1"):
            data = dict(row)
            doc = row[0]
            if table in TEXT:
                field = TEXT[table]
                content = data.pop(field)
                if field == "pdf":
                    content = extract(content)
                docs.append({"id": doc, "table": table, "text": content, "metadata": dict(data)})
            graph.add_node(doc, table=table, **data)
            for field in sorted(keys):
                if table == "field_visits" and field == "ticket":
                    graph.add_edge(row[field], doc, kind="visit")
                else:
                    graph.add_edge(doc, row[field], kind=field)
    for row in db.execute("SELECT * FROM material_issues ORDER BY lot,feeder"):
        graph.add_edge(
            row["lot"],
            row["source_lot"] or row["receipt"],
            kind="material",
            feeder=row["feeder"],
            kg=row["kg"],
        )
    return docs, graph


def save_jsonl(file, objects):
    with file.open("w", encoding="utf8", newline="\n") as f:
        for obj in objects:
            f.write(json.dumps(obj, sort_keys=True) + "\n")


def derive(folder):
    db = connect(folder)
    docs, g = materialize(db)
    out = folder / "derived"
    out.mkdir(exist_ok=True)
    save_jsonl(out / "documents.jsonl", docs)
    save_jsonl(out / "nodes.jsonl", ({"id": k, **v} for k, v in sorted(g.nodes(data=True))))
    save_jsonl(
        out / "edges.jsonl", ({"from": k, "to": j, **v} for k, j, v in sorted(g.edges(data=True)))
    )
    pdfs = folder / "pdf"
    pdfs.mkdir(exist_ok=True)
    for table in ("agreements", "supplier_audits"):
        for ref, blob in db.execute(f"SELECT ref,pdf FROM {table}"):
            (pdfs / (ref + ".pdf")).write_bytes(blob)
    db.close()
    print(len(docs), "documents,", g.number_of_nodes(), "nodes,", g.number_of_edges(), "edges")
    return docs, g


def embed(folder):
    import os

    os.environ.setdefault("OMP_NUM_THREADS", "4")
    os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
    import numpy as np
    from scipy.sparse import diags
    from sentence_transformers import SentenceTransformer
    from sklearn.preprocessing import normalize

    docs, g = derive(folder)
    out = folder / "derived"
    model = "intfloat/multilingual-e5-small"
    revision = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
    encoder = SentenceTransformer(model, revision=revision)
    print("Embedding on", encoder.device)
    vectors = encoder.encode(
        ["passage: " + d["text"] for d in docs],
        normalize_embeddings=True,
        batch_size=64,
        show_progress_bar=False,
    )
    np.save(out / "text.npy", vectors.astype("float32"))
    # Same structural projection as Exp9, in the order of nodes.jsonl.
    nodes = sorted(g)
    adj = nx.to_scipy_sparse_array(g.to_undirected(), nodelist=nodes, dtype=np.float32)
    transition = diags(1 / np.maximum(adj.sum(axis=1), 1)) @ adj
    signal = np.random.default_rng(2709).standard_normal((len(nodes), 256), dtype=np.float32)
    features = 0.5 * normalize(signal)
    for weight in (1, 0.5, 0.25):
        signal = transition @ signal
        features += weight * normalize(signal)
    np.save(out / "nodes.npy", normalize(features).astype("float32"))
    (out / "encoding.json").write_text(
        json.dumps(
            {
                "model": model,
                "revision": revision,
                "text": list(vectors.shape),
                "nodes": list(features.shape),
            },
            indent=2,
        )
        + "\n",
        encoding="utf8",
    )
    print(vectors.shape, features.shape)

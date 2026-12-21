"""Offline fixed-endpoint control. Only run outside of model sessions."""

import hashlib
import json
import os
from contextlib import closing

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
from scipy.sparse.csgraph import dijkstra

from audit14 import certificates, read, score
from corpus14 import ROOT, connect
from stores14 import METHODS, Stores

RUNS = ROOT / "runs"


def cases(pilot):
    if pilot:
        return {r["id"]: r["question"] for r in read(ROOT / "pilot14.json")}
    return {r["id"]: r["question"] for r in read(ROOT / "questions.json")}


def keys(pilot):
    if pilot:
        return {
            r["id"]: {k: r[k] for k in ["source", "target", "hops"]}
            for r in read(ROOT / "pilot14.json")
        }
    return read(ROOT / "key.json")


def stamp():
    h = hashlib.sha256()
    for file in (
        "stores14.py",
        "corpus14.py",
        "embed14.py",
        "audit14.py",
        "check14.py",
        "pilot14.json",
        "questions.json",
        "key.json",
        "TASK.md",
        ".cache/catalog.sqlite",
        ".cache/names.json",
        ".cache/declared.npz",
        ".cache/declared-role.npy",
        ".cache/passages.npy",
        ".cache/metadata.json",
    ):
        h.update(file.encode())
        with (ROOT / file).open("rb") as f:
            h.update(hashlib.file_digest(f, "sha256").digest())
    return h.hexdigest()


def preflight():
    store = Stores()
    with closing(connect()) as db:
        labels = certificates(db)

    def ends(pilot):
        return {rec[f] for rec in keys(pilot).values() for f in ("source", "target")}

    if ends(True) & ends(False):
        raise ValueError("pilot endpoint overlap")
    rows = []
    for m in METHODS:
        if not store.search(m, "desktop video editor"):
            raise ValueError(m)
    for pilot in [True, False]:
        for k, rec in keys(pilot).items():
            a, b = rec["source"], rec["target"]
            if (
                dijkstra(store.graph, indices=store.index[a], unweighted=True)[
                    store.index[b]
                ]
                != rec["hops"]
            ):
                raise ValueError(k)
            for method in METHODS:
                path, fields, expanded, layers, compared = store.route(method, a, b)
                if not score(rec, [store.names[i] for i in path], fields, labels):
                    raise ValueError((k, method))
                rows.append(
                    {
                        "id": k,
                        "method": method,
                        "pilot": pilot,
                        "hops": rec["hops"],
                        "expanded": expanded,
                        "layers": layers,
                        "compared": compared,
                    }
                )
            if len(rows) % 40 == 0:
                print(len(rows), "paths verified", flush=True)
    RUNS.mkdir(exist_ok=True)
    (RUNS / "control.json").write_text(
        json.dumps({"stamp": stamp(), "rows": rows}), encoding="utf8"
    )
    print(len(rows), "offline routes verified")


if __name__ == "__main__":
    preflight()

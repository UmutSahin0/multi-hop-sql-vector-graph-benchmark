"""Retrieval-only paired controls. Cached scores are never used for timing."""

import json
import os
from functools import lru_cache

from bench import cases, message, signature
from retrieve_erp import METHODS, Search, lines

WIDTHS = (1, 2, 4, 8, 16)


def reuse(fn):
    cached = lru_cache(maxsize=None)(fn)

    def call(*args):
        return cached(*(tuple(a) if isinstance(a, list) else a for a in args))

    return call


def compare(folder, out, split):
    os.environ.setdefault("OMP_NUM_THREADS", "4")
    os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
    from threadpoolctl import threadpool_limits

    queries = cases(folder, split)
    original = {(r["id"], r["method"]): r["prompt"] for r in lines(out / "search.jsonl")}
    with threadpool_limits(limits=4):
        engine = Search(folder)
        engine.encode = reuse(engine.encode)
        engine.sql.lexical = reuse(engine.sql.lexical)
        engine.vector.matrix = reuse(engine.vector.matrix)
        engine.vector.read = reuse(engine.vector.read)
        with (out / "controls.jsonl").open("x", encoding="utf8") as f:
            for i, q in enumerate(queries, 1):
                for width in WIDTHS:
                    for method in METHODS:
                        records, _ = engine.find(method, q["question"], width)
                        if (
                            width == 2
                            and signature(message(q["question"], records)) != original[q["id"], method]
                        ):
                            raise ValueError(f"Replay mismatch for {method} {q['id']}")
                        f.write(
                            json.dumps(
                                {"id": q["id"], "method": method, "width": width, "ids": list(records)}
                            )
                            + "\n"
                        )
                if i % 80 == 0:
                    print(i, "/", len(queries))
        engine.vector.q.close()

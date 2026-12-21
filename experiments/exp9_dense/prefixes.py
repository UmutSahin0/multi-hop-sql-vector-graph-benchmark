"""Re-run retrieval on nested prefixes without seeing any later clues."""

import json
from functools import lru_cache

from answer import HERE, PRIMARY, read


def run(out):
    from archive import load, snippets
    from retrieve import Experiment, Search, embedder, vectors

    db, records = load()
    rows = list(snippets(db, records))
    encoder = embedder()
    index = Search(db, rows, encoder, vectors(encoder, rows))
    # These controls compare accuracy only. Cache identical batches, never longer queries.
    index.dense = lru_cache(maxsize=1)(index.dense)
    experiment = Experiment(db, records, index)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("x", encoding="utf8") as f:
        for case in read(HERE / "questions_long.json"):
            for length in (5, 10, 15):
                clues = tuple(case["en"][:length])
                for method in PRIMARY:
                    result = experiment.retrieve(method, clues)
                    row = {"id": case["id"], "length": length, "method": method, "path": result["path"]}
                    print(json.dumps(row), file=f, flush=True)
    index.q.close()
    db.close()

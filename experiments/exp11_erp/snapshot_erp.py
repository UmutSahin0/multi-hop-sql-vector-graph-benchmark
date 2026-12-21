"""Publish a self-contained scored run and reproduce it without network access."""

import gzip
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from render_erp import render
from results_erp import evaluate

FILES = ("search.jsonl", "answers.jsonl", "controls.jsonl")


def publish(folder, out, split):
    rows, answers = evaluate(folder, out, split)
    ids = {row["id"] for row in rows}
    run = {name: (out / name).read_text(encoding="utf8") for name in FILES}
    run["prompts"] = {
        name: (out / "prompts" / name).read_text(encoding="utf8")
        for name in sorted({r["prompt"] for r in rows})
    }
    run["split"] = split
    run["questions"] = [
        q for q in json.loads((folder / "questions.json").read_text(encoding="utf8")) if q["id"] in ids
    ]
    run["keys"] = {
        k: v for k, v in json.loads((folder / "key.json").read_text(encoding="utf8")).items() if k in ids
    }
    summary = out / "summary"
    render(rows, answers, summary)
    (summary / "snapshot.json.gz").write_bytes(gzip.compress(json.dumps(run).encode(), mtime=0))
    print("Saved", summary)


def replay(summary):
    run = json.loads(gzip.decompress((summary / "snapshot.json.gz").read_bytes()))
    with TemporaryDirectory() as td:
        p = Path(td)
        for filename in FILES:
            (p / filename).write_text(run[filename], encoding="utf8")
        (p / "prompts").mkdir()
        for name, value in run["prompts"].items():
            if not re.fullmatch("[a-f0-9]{64}", name):
                raise ValueError("Unexpected prompt file")
            (p / "prompts" / name).write_text(value, encoding="utf8")
        (p / "key.json").write_text(json.dumps(run["keys"]), encoding="utf8")
        (p / "questions.json").write_text(json.dumps(run["questions"]), encoding="utf8")
        rows, answers = evaluate(p, p, run["split"])
        render(rows, answers, p)
        for f in ["metrics.csv", "observations.csv", "report.md"]:
            if (p / f).read_text(encoding="utf8") != (summary / f).read_text(encoding="utf8"):
                raise ValueError(f"Inconsistent {f}")
        print(f"Reproduced {len(rows)} search results and {len(answers)} distinct model inputs")

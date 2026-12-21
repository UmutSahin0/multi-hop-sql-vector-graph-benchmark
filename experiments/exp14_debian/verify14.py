"""Reconcile the complete private API logs and exported accuracy/usage. No provider calls."""

import csv
import json
from collections import Counter
from contextlib import closing

from audit14 import certificates, check, score
from check14 import cases, keys
from corpus14 import ROOT, connect
from run14 import gate, journal, load, protocol


def verify():
    token = protocol()
    seen = set()
    with closing(connect()) as db:
        labels = certificates(db)
    for pilot in [True, False]:
        split = "pilot" if pilot else "main"
        directory = ROOT / "results" / split
        rows = load(pilot, token)
        if pilot:
            check(gate(rows), "pilot failed")
        with (directory / "sessions.csv").open(encoding="utf-8-sig") as f:
            metrics = {(r["id"], r["method"]): r for r in csv.DictReader(f)}
        check(len(rows) == len(metrics), "incomplete CSV")
        results = []
        reference = keys(pilot)
        questions = cases(pilot)
        summary = Counter()
        for t in rows:
            k, m = t["id"], t["method"]
            row = metrics[k, m]
            events = t["turns"]
            log = journal(pilot, k, m).with_suffix(".log")
            raw = [
                json.loads(line) for line in log.read_text(encoding="utf8").splitlines()
            ]
            check(raw == [e["reply"] for e in events], "journal mismatch")
            visible = set()
            material = []
            for e in events:
                reply = e["reply"]
                check(reply["request_id"] not in seen, "duplicate ID")
                seen.add(reply["request_id"])
                state = json.loads(e["request"]["messages"][0]["content"])
                check(state["question"] == questions[k], "question mismatch")
                for record in state["records"]:
                    check(record in material, "record was never retrieved")
                    if record["id"].startswith("route/") and record["path"]:
                        visible.add((tuple(record["path"]), tuple(record["fields"])))
                for result in e["results"]:
                    material.extend(result["payload"].get("rows", []))
            for f in ("input", "output"):
                check(sum(r[f] for r in raw) == int(row[f]), "usage mismatch")
            ans = t["response"]
            if t["status"] == "submit":
                check(
                    ans
                    in [
                        p.get("input")
                        for p in raw[-1]["content"]
                        if p.get("name") == "submit"
                    ],
                    "reply mismatch",
                )
            p, fields = ans.get("path"), ans.get("fields")
            ok = (
                score(reference[k], p, fields, labels)
                and (tuple(p), tuple(fields)) in visible
            )
            check(ok == bool(int(row["correct"])), "score disagreement")
            summary[m] += int(ok)
            results.append(
                {
                    "id": k,
                    "method": m,
                    "status": t["status"],
                    "answer": ans,
                    "visible_routes": [
                        {"path": p, "fields": fields} for p, fields in sorted(visible)
                    ],
                }
            )
        (directory / "answers.json").write_text(
            json.dumps(results, indent=2, ensure_ascii=True) + "\n", encoding="utf8"
        )
        print(split, len(rows), summary)
    print(len(seen), "unique replies audited")


if __name__ == "__main__":
    verify()

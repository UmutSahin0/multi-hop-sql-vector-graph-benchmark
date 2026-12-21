"""Recheck exported answers, supported routes and aggregates without model calls."""

import csv
from contextlib import closing

from audit14 import certificates, check, read, score
from check14 import keys
from corpus14 import ROOT, connect
from report14 import METHODS, aggregate


def csv_rows(path):
    with path.open(encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def replay():
    with closing(connect()) as db:
        labels = certificates(db)
    for split in ("main", "pilot"):
        base = ROOT / "results" / split
        reference = keys(split == "pilot")
        answers = read(base / "answers.json")
        records = {(x["id"], x["method"]): x for x in answers}
        expected = {(k, m) for k in reference for m in METHODS}
        check(
            set(records) == expected and len(answers) == len(records),
            "incomplete answers",
        )
        rows = []
        for row in csv_rows(base / "sessions.csv"):
            for k, v in list(row.items()):
                if k not in ("id", "method", "status"):
                    row[k] = float(v) if k in ("ms", "retrieval_ms") else int(v)
            item = records.pop((row["id"], row["method"]))
            ref = reference[row["id"]]
            answer = item["answer"]
            correct = (
                item["status"] == "submit"
                and answer in item["visible_routes"]
                and score(ref, answer.get("path"), answer.get("fields"), labels)
            )
            check(
                int(correct) == row["correct"] and ref["hops"] == row["hops"],
                "score mismatch",
            )
            rows.append(row)
        check(not records, "missing session")
        for width, file in [(1, "by_hop"), (5, "groups"), (20, "overall")]:
            outputs = aggregate(rows, width)
            for a, b in zip(outputs, csv_rows(base / (file + ".csv")), strict=True):
                check(
                    {k: "" if v is None else str(v) for k, v in a.items()} == b,
                    "aggregate mismatch",
                )
        print(split, len(rows), "answers and totals matched")


if __name__ == "__main__":
    replay()

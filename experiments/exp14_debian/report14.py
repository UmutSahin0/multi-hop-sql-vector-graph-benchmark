"""Rebuild descriptive reports from complete session journals, never from partial data."""

import argparse
import csv
from contextlib import closing
from statistics import mean, median

from audit14 import certificates, read, score
from check14 import RUNS, keys
from corpus14 import ROOT, connect
from run14 import METHODS, gate, grounded, load, protocol, visible_routes


def details(trials, reference, labels, control):
    rows = []
    for t in trials:
        k, m = t["id"], t["method"]
        answer = reference[k]
        response = t["response"]
        path = response.get("path")
        fields = response.get("fields")
        routes = visible_routes(t)
        supported = grounded(t)
        source = answer["source"]
        target = answer["target"]
        both = source in t["seen"] and target in t["seen"]
        chosen = any(p[0] == source and p[-1] == target for p, _ in routes)
        endpoints = (
            isinstance(path, list)
            and len(path) >= 2
            and path[0] == source
            and path[-1] == target
        )
        ok = supported and score(answer, path, fields, labels)
        if ok and not (both and chosen):
            raise ValueError("Missing evidence")
        metrics = t["metrics"]
        searches = sum(step["tool"] == "search" for step in metrics)
        layers = sum(step.get("layers", 0) for step in metrics)
        fixed = control[k, m]
        rows.append(
            {
                "id": k,
                "method": m,
                "hops": answer["hops"],
                "correct": int(ok),
                "status": t["status"],
                "both_candidates_seen": int(both),
                "correct_route_seen": int(chosen),
                "final_endpoints": int(endpoints),
                "grounded": int(supported),
                "ms": round(t["total_ms"], 3),
                "retrieval_ms": round(t["retrieval_ms"], 3),
                "input": t["input"],
                "output": t["output"],
                "calls": t["calls"],
                "tool_calls": t["queries"],
                "searches": searches,
                "e5_queries": searches if m == "vector" else 0,
                "routes": len(metrics) - searches,
                "ranked_layers": layers,
                "cosines_in_walk": sum(step.get("compared", 0) for step in metrics),
                "expanded": sum(step.get("expanded", 0) for step in metrics),
                "control_expanded": fixed["expanded"],
                "control_layers": fixed["layers"],
            }
        )
    return rows


def table(rows, group):
    ok = [r for r in rows if r["correct"]]
    rec = {
        "hop_group": group,
        "method": rows[0]["method"],
        "n": len(rows),
        "correct": len(ok),
        "accuracy_pct": round(100 * len(ok) / len(rows), 2),
    }
    for f in (
        "both_candidates_seen",
        "correct_route_seen",
        "final_endpoints",
        "grounded",
        "calls",
        "tool_calls",
        "searches",
        "e5_queries",
        "routes",
        "ranked_layers",
        "cosines_in_walk",
        "expanded",
        "control_expanded",
        "control_layers",
        "ms",
        "retrieval_ms",
        "input",
        "output",
    ):
        rec["avg_" + f] = round(mean(r[f] for r in rows), 3)
    rec["median_ms"] = round(median(r["ms"] for r in rows), 3)
    for f in ("input", "output"):
        total = sum(r[f] for r in rows)
        rec["total_" + f] = total
        rec[f + "_per_success"] = round(total / len(ok), 2) if ok else None
        rec[f + "_successful_only"] = round(mean(r[f] for r in ok), 2) if ok else None
    return rec


def aggregate(rows, width):
    stats = []
    for start in range(1, 21, width):
        cells = []
        for m in METHODS:
            chunk = [
                r
                for r in rows
                if r["method"] == m and start <= r["hops"] < start + width
            ]
            if chunk:
                label = str(start) if width == 1 else f"{start}–{start + width - 1}"
                cells.append(table(chunk, label))
        if not cells:
            continue
        if len(cells) != 4 or len({c["n"] for c in cells}) != 1:
            raise ValueError("unbalanced methods")
        for c in cells:
            for f in ("ms", "input", "output"):
                c[f + "_vs_sql"] = round(c["avg_" + f] / cells[0]["avg_" + f], 3)
        stats.extend(cells)
    return stats


def save(path, items):
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        w = csv.DictWriter(stream, fieldnames=items[0].keys())
        w.writeheader()
        w.writerows(items)


def report(pilot):
    token = protocol()
    trials = load(pilot, token)
    if not pilot and not gate(load(True, token)):
        raise ValueError("Unqualified pilot")
    control = {(r["id"], r["method"]): r for r in read(RUNS / "control.json")["rows"]}
    with closing(connect()) as db:
        rows = details(trials, keys(pilot), certificates(db), control)
    dest = ROOT / "results" / ("pilot" if pilot else "main")
    dest.mkdir(exist_ok=True, parents=True)
    save(dest / "sessions.csv", rows)
    for width, name in [(1, "by_hop"), (5, "groups"), (20, "overall")]:
        cells = aggregate(rows, width)
        save(dest / (name + ".csv"), cells)
        if width > 1:
            for c in cells:
                print(
                    c["hop_group"],
                    c["method"],
                    c["correct"],
                    c["n"],
                    c["accuracy_pct"],
                    c["avg_ms"],
                    c["avg_input"],
                    c["avg_output"],
                )
    print("Total", *[sum(t[f] for t in trials) for f in ("calls", "input", "output")])
    print("protocol", token)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["pilot", "main"])
    report(parser.parse_args().mode == "pilot")

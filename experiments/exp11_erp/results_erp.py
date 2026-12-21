"""Offline scoring. This is the only stage that needs reference answers."""

import csv
import json
import re
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from statistics import mean

from bench import MODEL, signature
from retrieve_erp import METHODS, lines, target
from widths import WIDTHS

NAMES = {"sql": "SQL", "vector": "VectorDB", "graph": "Graph", "graph_embedding": "Graph Embedding"}


def money(v):
    return Decimal(re.sub(r"\s+|USD|\$|,", "", str(v), flags=re.IGNORECASE))


def prediction(response):
    """Deterministic calculator. It only sees the model's submitted fields."""
    if not response.get("supplier"):
        return response.get("answer")
    try:
        if all(k in response for k in ("kg", "cents_per_kg", "rate", "cap")):
            gross = (
                money(response["kg"]) * money(response["cents_per_kg"]) * money(response["rate"]) / 10000
            )
            value = min(gross.quantize(Decimal(".01"), rounding=ROUND_HALF_UP), money(response["cap"]))
        else:
            value = money(response["answer"])
        return {"supplier": response["supplier"], "usd": str(value)}
    except (KeyError, InvalidOperation, TypeError):
        return None


def norm(v):
    return " ".join(str(v).casefold().split())


def matches(pred, gold):
    if pred is None:
        return False
    try:
        if isinstance(gold, dict):
            return (
                isinstance(pred, dict)
                and norm(pred["supplier"]) == norm(gold["supplier"])
                and money(pred["usd"]) == money(gold["usd"])
            )
        if re.fullmatch(r"\d+\.\d+", gold):
            return money(pred) == money(gold)
        return norm(pred) == norm(gold)
    except (KeyError, InvalidOperation):
        return False


def trace(records, response):
    root = next(k for k in records if k.startswith("CS-"))
    route = [root]
    feeds = iter(re.sub("[^AB]", "", str(response.get("feeds", "")).upper()))
    while route[-1] in records and records[route[-1]].get("links"):
        links = records[route[-1]]["links"]
        if len(route) == 1:
            k = response.get("visit")
        elif len(links) == 1:
            k = next(iter(links))
        else:
            k = next(feeds, None)
        dest = links.get(k)
        if not dest or dest in route:
            break
        route.append(dest)
    return route


def unique(rows, fields):
    result = {}
    for r in rows:
        key = tuple(r[k] for k in fields)
        if key in result:
            raise ValueError(f"Duplicate record {key}")
        result[key] = r
    return result


def evaluate(folder, out, split):
    keys = {
        k: v
        for k, v in json.loads((folder / "key.json").read_text(encoding="utf8")).items()
        if v["split"] == split
    }
    questions = {
        q["id"]: q["question"]
        for q in json.loads((folder / "questions.json").read_text(encoding="utf8"))
    }
    searches = unique(lines(out / "search.jsonl"), ["id", "method"])
    answers = unique(lines(out / "answers.jsonl"), ["prompt"])
    expected = {(k, m) for k in keys for m in METHODS}
    if set(searches) != expected or set(answers) != {(r["prompt"],) for r in searches.values()}:
        raise ValueError("Search and answer files must be complete")
    rows = []
    for (k, method), s in searches.items():
        name = s["prompt"]
        content = (out / "prompts" / name).read_text(encoding="utf8")
        data = json.loads(content)
        gold = keys[k]
        a = answers[name,]
        if signature(content) != name or data["question"] != questions[k] or a["model"] != MODEL:
            raise ValueError(k)
        rec = data["records"]
        path = gold["path"]
        if len(rec) != s["reads"]:
            raise ValueError(k)
        result = a["response"] if a["stop"] == "tool_use" else {}
        pred = prediction(result) if target(questions[k]) == "agreements" else result.get("answer")
        if target(questions[k]) == "suppliers" and isinstance(pred, str):
            sites = re.findall(r"\b[A-Za-z]+ depot \d+\b", pred, flags=re.IGNORECASE)
            if len(sites) == 1:
                pred = sites[0]
        ok = matches(pred, gold["answer"])
        selected = trace(rec, result)
        covered = set(path) <= set(rec)
        rows.append(
            {
                "id": k,
                "method": method,
                "hops": gold["hops"],
                "semantic_steps": gold["semantic_steps"],
                "correct": int(ok),
                "covered": int(covered),
                "traced": int(selected == path),
                "supported": int(ok and selected == path),
                "input": a["input"],
                "output": a["output"],
                "retrieval_ms": s["ms"],
                "model_ms": a["ms"],
                "total_ms": round(s["ms"] + a["ms"], 5),
                "text_queries": s["text_queries"],
                "node_queries": s["node_queries"],
                "lexical_queries": s["lexical_queries"],
                "records": len(rec),
                "stop": a["stop"],
                "prompt": name,
                "prediction": json.dumps(pred, ensure_ascii=False),
                "trace": " ".join(selected),
            }
        )
    controls = unique(lines(out / "controls.jsonl"), ["id", "method", "width"])
    if set(controls) != {(k, m, w) for k, m in expected for w in WIDTHS}:
        raise ValueError("Incomplete sensitivity run")
    for row in rows:
        for w in WIDTHS:
            ids = controls[row["id"], row["method"], w]["ids"]
            row[f"coverage_at_{w}"] = int(set(keys[row["id"]]["path"]) <= set(ids))
            row[f"records_at_{w}"] = len(ids)
        if row["coverage_at_2"] != row["covered"]:
            raise ValueError("Replay mismatch")
    return sorted(rows, key=lambda r: (r["hops"], r["id"], r["method"])), list(answers.values())


def div(a, b):
    return round(a / b, 5) if b else None


def summarize(block):
    n = len(block)
    wins = sum(r["correct"] for r in block)
    data = {"n": n, "correct": wins}
    for k in ("correct", "covered", "traced", "supported"):
        data[k + "_pct"] = round(100 * mean(r[k] for r in block), 3)
    for k in (
        "retrieval_ms",
        "model_ms",
        "total_ms",
        "input",
        "output",
        "text_queries",
        "node_queries",
        "lexical_queries",
        "records",
    ):
        data[k] = round(mean(r[k] for r in block), 5)
    for k in ("input", "output"):
        data[k + "_per_success"] = div(sum(r[k] for r in block), wins)
        data[k + "_correct_only"] = div(sum(r[k] for r in block if r["correct"]), wins)
    for w in WIDTHS:
        data[f"coverage_at_{w}_pct"] = round(100 * mean(r[f"coverage_at_{w}"] for r in block), 3)
        data[f"records_at_{w}"] = round(mean(r[f"records_at_{w}"] for r in block), 3)
    return data


def aggregate(rows):
    groups = defaultdict(list)
    for r in rows:
        h = r["hops"]
        lo = 1 + (h - 1) // 5 * 5
        for kind, label in [
            ("all", "1-20"),
            ("band", f"{lo}-{lo + 4}"),
            ("hop", str(h)),
            ("semantic", str(r["semantic_steps"])),
            ("joint", f"{h}/{r['semantic_steps']}"),
        ]:
            groups[kind, label].append(r)
    stats = []
    for (kind, label), group in groups.items():
        base = summarize([r for r in group if r["method"] == "sql"])
        for m in METHODS:
            data = summarize([r for r in group if r["method"] == m])
            for k in (
                "correct_pct",
                "retrieval_ms",
                "total_ms",
                "input",
                "output",
                "input_per_success",
                "output_per_success",
            ):
                data[k + "_vs_sql"] = div(data[k], base[k]) if data[k] is not None else None
            stats.append({"group": kind, "value": label, "method": m, **data})
    return stats


def write_csv(file, rows):
    with file.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

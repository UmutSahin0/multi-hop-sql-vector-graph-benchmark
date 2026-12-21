"""Offline development controls. Known IDs test access parity only and are never agent prompts."""

import json
from collections import Counter

from agent12 import METHODS, show
from grading import Grader
from qualification import check, qualify
from stores import Stores


def lookup(store, method, ids):
    if method == "sql":
        # Offline fixtures supply known primary keys, not generated SQL from model output.
        terms = ",".join("('" + k + "')" for k in ids)
        return store.call(
            method,
            "sql_select",
            {"sql": "WITH wanted(id) AS (VALUES " + terms + ") SELECT id FROM wanted"},
        )
    if method == "vector":
        return store.call(method, "metadata", {"filters": {"id": ids}})
    return store.call(method, "nodes", {"ids": ids})


def audit(folder):
    qualify(folder, "dev")
    store = Stores(folder)
    grader = Grader(folder)
    keys = json.loads((folder / "key.json").read_text(encoding="utf8"))
    checks = Counter()
    for k, v in keys.items():
        ref = grader._references[k]
        kg, price, rate, cap = ref.inputs
        answer = {
            "visit": ref.visit,
            "feeds": ref.feeds,
            "supplier": ref.answer["supplier"],
            "category": ref.category,
            "kg": kg,
            "cents_per_kg": price,
            "rate": rate,
            "cap": float(cap),
        }
        path = v["path"]
        for method in METHODS:
            seen = set()
            for i in range(0, len(path), 6):
                records = lookup(store, method, path[i : i + 6])
                seen.update(show(records)[1])
            check(grader.score(k, answer, seen)["strict"], (k, method))
            checks["reachable"] += 1
        for field, bad in [
            ("visit", "other"),
            ("feeds", ref.feeds + "A"),
            ("category", "other"),
            ("kg", kg + 1),
            ("rate", rate + 1),
            ("cents_per_kg", price + 1),
            ("cap", int(cap) + 1),
        ]:
            result = grader.score(k, {**answer, field: bad}, seen)
            check(not result["strict"], field)
            checks["mutations"] += 1
            checks["masked"] += int(result["correct"] and field in ("kg", "rate", "cents_per_kg", "cap"))
        for item in ref.required_ids:
            check(not grader.score(k, answer, seen - {item})["strict"], item)
            checks["omissions"] += 1
    print(dict(checks))
    return checks

"""Offline source checks only. Never imported by the agent or retrieval tools."""

import json
import re
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from itertools import pairwise

import networkx as nx

from grading import Grader

# Separate language checks. Work orders do not carry machine-readable fault flags.
WORDS = {
    "Thermal overload": ("hot|warm", "temperature|overheat|thermal"),
    "Intermittent connection": (
        "interrupts power|goes dark|loses power",
        "flexion|continuity|open circuits",
    ),
    "Sheath splitting": ("crack|coming apart|tore", "fractured|split|fissure"),
    "Voltage loss": ("voltage|fewer volts", "line drop|receiver voltage|drop in potential"),
}


def check(condition, why):
    if not condition:
        raise ValueError(why)


def interpret(note, field):
    matches = [name for name, terms in WORDS.items() if re.search(terms[field], note, re.IGNORECASE)]
    check(len(matches) == 1, "Ambiguous service text")
    return matches[0]


def direction(note):
    matches = re.findall(r"(?:followed reel |Only feed |After replacing |With )([AB])\b", note)
    check(len(matches) == 1, "Ambiguous work order")
    return matches[0]


def qualify(folder, split):
    grader = Grader(folder)
    keys = json.loads((folder / "key.json").read_text())
    tasks = json.loads((folder / "questions.json").read_text())
    check(len(tasks) == len(keys) == (32 if split == "dev" else 480), "Case count")
    check(set(keys) == {q["id"] for q in tasks}, "Case keys")
    by_block = defaultdict(list)
    graph = nx.DiGraph()
    for line in (folder / "derived" / "edges.jsonl").read_text().splitlines():
        e = json.loads(line)
        graph.add_edge(e["from"], e["to"])
    check(nx.is_directed_acyclic_graph(graph), "Unexpected cycles")
    groups = {k: i for i, cc in enumerate(nx.weakly_connected_components(graph)) for k in cc}
    check(len({groups[v["path"][0]] for v in keys.values()}) == len(keys), "Shared supply chains")
    with closing(
        sqlite3.connect((folder / "erp.sqlite").resolve().as_uri() + "?mode=ro", uri=True)
    ) as db:
        check(not db.execute("PRAGMA foreign_key_check").fetchall(), "Invalid ERP references")
        for q in tasks:
            k = keys[q["id"]]
            path = k["path"]
            check(k["split"] == split and set(q) == {"id", "question"}, "Question shape")
            check(re.findall(r"[A-Z]{2}-\d+", q["question"]) == [path[0]], "Exposed route")
            root = path[0]
            check(nx.shortest_path_length(graph, root, path[-1]) == k["hops"], "Shortcut")
            check(all(graph.has_edge(a, b) for a, b in pairwise(path)), "Bad route")
            problem = db.execute("SELECT complaint FROM tickets WHERE ticket=?", (root,)).fetchone()[0]
            category = interpret(problem, 0)
            visits = db.execute(
                "SELECT visit,report FROM field_visits WHERE ticket=?", (root,)
            ).fetchall()
            check(
                len(visits) == 2
                and [v for v, text in visits if interpret(text, 1) == category] == [path[1]],
                "Visit",
            )
            check(k["category"] == category, "Symptom mismatch")
            for lot, dest in pairwise(path[3:-3]):
                options = dict(
                    db.execute(
                        "SELECT feeder,coalesce(source_lot,receipt) FROM material_issues WHERE lot=?",
                        (lot,),
                    )
                )
                log = db.execute("SELECT shift_log FROM work_orders WHERE lot=?", (lot,)).fetchone()[0]
                check(options[direction(log) if len(options) > 1 else "A"] == dest, "Wrong feed")
            ref = grader._references[q["id"]]
            kg, cents, rate, cap = ref.inputs
            capped = kg * cents * rate > cap * 10000
            by_block[k["block"]].append((k["hops"], k["forks"], category, capped))
    strata = Counter()
    for block in by_block.values():
        check(
            len(block) == 4 and {(h, f) for h, f, _, _ in block} == {(10, 0), (10, 3), (20, 0), (20, 3)},
            "Block",
        )
        check(len({(c, cap) for _, _, c, cap in block}) == 1, "Unmatched strata")
        strata[block[0][2:]] += 1
    check(len(strata) == 8 and len(set(strata.values())) == 1, "Imbalance")
    print(len(tasks), "isolated cases,", len(by_block), "matched blocks, references validated")

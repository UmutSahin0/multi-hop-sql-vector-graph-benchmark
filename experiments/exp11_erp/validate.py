"""Evaluation only. Reconstruct each reference from the actual business records."""

import json
import re
from collections import Counter, defaultdict
from decimal import ROUND_HALF_UP, Decimal

import networkx as nx

from derive import connect, materialize


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def unique(items):
    (item,) = items
    return item


# These checks are deliberately independent of the generator. Never expose
# this synthetic-data oracle to the systems under evaluation.
CATEGORIES = {
    "Thermal overload": ("hot|warms up|scorching", "temperature|overheated|excess heat"),
    "Intermittent connection": (
        "cuts out|flicker|stops and starts|goes dead",
        "continuity|opens briefly|intermittently",
    ),
    "Sheath splitting": ("cracking|opened along|coming apart|long splits", "fracture|tear|cracks"),
    "Voltage loss": ("voltage|reads low|fewer volts", "potential falls|voltage|lost too many volts"),
}


def resolve(question, rows, visits, issues, text):
    ticket = unique(re.findall(r"CS-\d+", question))
    path = [ticket]
    complaint = text[ticket]
    category = unique(k for k, (a, b) in CATEGORIES.items() if re.search(a, complaint))
    visit = unique(v for v in visits[ticket] if re.search(CATEGORIES[category][1], text[v]))
    path.append(visit)
    semantic = 1
    if "technician" in question or "attended" in question:
        return path, semantic, rows[visit]["engineer"]
    dn = rows[visit]["dispatch"]
    path.append(dn)
    if "tracking" in question:
        return path, semantic, rows[dn]["tracking"]
    lot = rows[dn]["lot"]
    path.append(lot)
    if "line" in question:
        return path, semantic, rows[lot]["line"]
    while lot in issues:
        options = issues[lot]
        if len(options) == 1:
            lot = unique(options.values())
        else:
            semantic += 1
            log = text[lot]
            match = unique(
                re.findall(
                    r"(?:follows feed|only on feed|isolating feed|suspect reel was on feed|Only feed) ([AB])",
                    log,
                )
            )
            lot = options[match]
        require(lot not in path, "Cycle")
        path.append(lot)
    rec = rows[lot]
    if "mill heat" in question:
        return path, semantic, rec["mill_heat"]
    path.append(rec["po"])
    po = rows[path[-1]]
    price = Decimal(po["cents_per_kg"]) / 100
    if "per kg" in question or "per kilogram" in question:
        return path, semantic, f"{price:.2f}"
    path.append(po["vendor"])
    vendor = rows[path[-1]]
    if "dispatch" in question:
        return path, semantic, vendor["dispatch_site"]
    require("credit" in question or "claim" in question, question)
    path.append(vendor["agreement"])
    agreement = text[path[-1]]
    require(vendor["name"] in agreement, path[-1])
    rate, cap = unique(re.findall(category + r"\s+(\d+)%\s+(\d+\.\d{2})", agreement))
    claim = (price * rec["kg"] * Decimal(rate) / 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return path, semantic + 1, {"supplier": vendor["name"], "usd": str(min(Decimal(cap), claim))}


def check(folder, embeddings=False):
    db = connect(folder)
    require(not list(db.execute("PRAGMA foreign_key_check")), "Broken references")
    require(db.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "SQLite integrity")
    docs, graph = materialize(db)
    text = {d["id"]: d["text"] for d in docs}
    require(len(text) >= 10000 and len(text) == len(docs), "Document count")
    require(nx.is_directed_acyclic_graph(graph), "Operational cycle")
    rows = graph.nodes
    visits = defaultdict(list)
    issues = defaultdict(dict)
    for v, ticket, delivery in db.execute("SELECT visit,ticket,dispatch FROM field_visits"):
        visits[ticket].append(v)
        require(rows[rows[delivery]["so"]]["account"] == rows[ticket]["account"], ticket)
    for lot, feeder, kg, source, rec in db.execute("SELECT * FROM material_issues"):
        issues[lot][feeder] = source or rec
        require((rows[source]["closed"] if source else rows[rec]["received"]) < rows[lot]["closed"], lot)
    for table in ("agreements", "supplier_audits"):
        for ref, blob in db.execute(f"SELECT ref,pdf FROM {table}"):
            require(ref in text[ref], ref)
            if embeddings:
                require((folder / "pdf" / (ref + ".pdf")).read_bytes() == blob, ref)
    keys = json.loads((folder / "key.json").read_text(encoding="utf8"))
    questions = json.loads((folder / "questions.json").read_text(encoding="utf8"))
    require(len(keys) == len(questions) == 600 and set(keys) == {q["id"] for q in questions}, "Pairs")
    starts = set()
    counts = Counter()
    groups = defaultdict(set)
    for q in questions:
        require(
            set(q) == {"id", "question"}
            and not re.search(r"\bhops?\b|(?:WO|AG|PO|VN|DN|FV|GR)-\d+", q["question"]),
            q,
        )
        path, n, answer = resolve(q["question"], rows, visits, issues, text)
        k = keys[q["id"]]
        depth = len(path) - 1
        require((path, n, answer, depth) == (k["path"], k["semantic_steps"], k["answer"], k["hops"]), q)
        require(nx.shortest_path_length(graph, path[0], path[-1]) == depth, q)
        starts.add(path[0])
        counts[depth, k["split"]] += 1
        groups[k["split"]].add(path[0])
    require(len(starts) == 600, "Repeated ticket")
    require(all(counts[i, "dev"] == 6 and counts[i, "test"] == 24 for i in range(1, 21)), counts)
    for component in nx.weakly_connected_components(graph):
        require(not (component & groups["dev"] and component & groups["test"]), "Shared component")
    if embeddings:
        import numpy as np

        out = folder / "derived"
        for name, expected in [
            ("documents", docs),
            ("nodes", [{"id": k, **v} for k, v in sorted(graph.nodes(data=True))]),
            ("edges", [{"from": a, "to": b, **v} for a, b, v in sorted(graph.edges(data=True))]),
        ]:
            require(
                [
                    json.loads(line)
                    for line in (out / (name + ".jsonl")).read_text(encoding="utf8").splitlines()
                ]
                == expected,
                name,
            )
        for name, shape in (("text", (len(docs), 384)), ("nodes", (len(rows), 256))):
            arr = np.load(out / (name + ".npy"), allow_pickle=False)
            require(
                arr.shape == shape and np.allclose(np.linalg.norm(arr, axis=1), 1, atol=0.0001), name
            )
    print("600 answers, paths, depths and semantic labels verified, no shared dev/test components.")
    print("Text records:", Counter(d["table"] for d in docs))
    print("Semantic decisions:", sorted(Counter(k["semantic_steps"] for k in keys.values()).items()))
    db.close()

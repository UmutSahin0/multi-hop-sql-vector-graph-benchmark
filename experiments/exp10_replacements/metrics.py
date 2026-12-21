"""Offline scoring, separated from search. No key is read during a search."""

import csv
import json
from statistics import mean, median

from protocol import HERE, METHODS, MODES

NAMES = {"sql": "SQL", "vector": "VectorDB", "graph": "Graph", "graph_embedding": "Graph Embedding"}


def evaluate(directory):
    keys = json.loads((HERE / "key.json").read_text(encoding="utf8"))
    questions = json.loads((HERE / "questions.json").read_text(encoding="utf8"))
    rows = [
        json.loads(line) for line in (directory / "search.jsonl").read_text(encoding="utf8").splitlines()
    ]
    expected = {(k, m, s) for k in keys for m in METHODS for s in MODES}
    actual = {(x["id"], x["method"], x["mode"]) for x in rows}
    if (
        len(keys) != 60
        or set(keys) != {q["id"] for q in questions}
        or actual != expected
        or len(rows) != len(expected)
    ):
        raise ValueError("Expected exactly one result per case, method and mode")
    for r in rows:
        key = keys[r["id"]]
        path = key["path"]
        terminal = r["status"] == "terminal"
        if r["answer"] != (r["path"][-1] if terminal else None) or len(path) != key["hops"] + 1:
            raise ValueError(r["id"])
        r.update(
            hops=key["hops"],
            first=r["path"][:1] == path[:1],
            final=r["answer"] == path[-1],
            complete=terminal and r["path"] == path,
        )
    return keys, questions, rows


def group(rows):
    for mode in MODES:
        for lo, hi in [(1, 20), *((i, i + 4) for i in range(1, 21, 5)), *((i, i) for i in range(1, 21))]:
            for method in METHODS:
                block = [
                    r
                    for r in rows
                    if r["mode"] == mode and r["method"] == method and lo <= r["hops"] <= hi
                ]
                n = len(block)
                ok = sum(r["complete"] for r in block)
                yield {
                    "mode": mode,
                    "hops": f"{lo}-{hi}" if lo != hi else str(lo),
                    "method": method,
                    "n": n,
                    "first": sum(r["first"] for r in block),
                    "final": sum(r["final"] for r in block),
                    "complete": ok,
                    "complete_pct": round(ok * 100 / n, 2),
                    "mean_ms": round(mean(r["ms"] for r in block), 5),
                    "median_ms": round(median(r["ms"] for r in block), 5),
                    "text_queries": sum(r["text_queries"] for r in block),
                    "node_queries": sum(r["node_queries"] for r in block),
                }


def publish(directory):
    keys, _questions, rows = evaluate(directory)
    stats = list(group(rows))
    with (directory / "metrics.csv").open("w", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=stats[0])
        writer.writeheader()
        writer.writerows(stats)
    lines = [
        "# Exp10 · Tek soruyla RFC değişim geçmişi",
        "",
        "[Yöntem](../README.md) · [Sorular](../questions.json) · [Cevap anahtarı](../key.json) · [Aramalar](search.jsonl) · [Her geçiş sayısı için CSV](metrics.csv)",
        "",
        (
            "Aynı 60 başlangıç iki biçimde soruldu. Bir hop, eski RFC’den onu yürürlükten kaldıran RFC’ye bir geçiştir. "
            "İlk belge, son belge ve tam sıra ayrı ölçülür. Ana başarı ölçütü eksiksiz, doğru sıradır. "
            "Tüm aramalar yereldir. Üretici model çağrısı yapılmadı."
        ),
        "",
    ]
    for mode, title in [("topic", "Yayın ayı ve konu"), ("number", "RFC numarası biliniyor")]:
        lines.extend(
            [
                "## " + title,
                "",
                "| Hop | Yöntem | İlk belge | Son belge | Tam sıra | Başarı | Ort. ms | Medyan ms |",
                "|---|---|---:|---:|---:|---:|---:|---:|",
            ]
        )
        for s in stats:
            if s["mode"] != mode or "-" not in s["hops"]:
                continue
            n = s["n"]
            lines.append(
                f"| {s['hops']} | {NAMES[s['method']]} | {s['first']}/{n} | {s['final']}/{n} | {s['complete']}/{n} | %{s['complete_pct']:.1f} | {s['mean_ms']:.4f} | {s['median_ms']:.4f} |"
            )
        lines.append("")
    lines.extend(["## Eksik veya yanlış sıralar", ""])
    misses = [r for r in rows if not r["complete"]]
    for r in sorted(misses, key=lambda x: (x["id"], x["method"])):
        k = keys[r["id"]]
        lines.append(
            f"- {r['id']} ({r['mode']}, {NAMES[r['method']]}) için beklenen başlangıç {k['path'][0]}, bulunan {(r['path'] or ['—'])[0]}. Durum \u0060{r['status']}\u0060."
        )
    if not misses:
        lines.append("Tüm sıralar doğru.")
    lines.extend(
        [
            "",
            "## Örneklem",
            "",
            "Her satır aynı 60 başlangıcın bir alt grubudur. Tek bir yayın bulunan aylarda tarih belgeyi tek başına belirleyebilir.",
            "",
            "| Hop | Soru | Farklı son belge | Farklı belge | Tek yayınlı ay |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    for lo in range(1, 21, 5):
        subset = [k for k in keys.values() if lo <= k["hops"] < lo + 5]
        lines.append(
            f"| {lo}–{lo + 4} | {len(subset)} | {len({k['path'][-1] for k in subset})} | {len({d for k in subset for d in k['path']})} | {sum(k['month_size'] == 1 for k in subset)} |"
        )
    (directory / "report.md").write_text("\n".join(lines) + "\n", encoding="utf8")
    print(len(rows), "measured lookups,", len(misses), "incomplete or incorrect paths")

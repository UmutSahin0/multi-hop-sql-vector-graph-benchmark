"""Compare English results across depth bands and on nested prefixes of the longer cases."""

import csv
from collections import Counter

from answer import HERE, PRIMARY, lines, read
from report import NAMES, fmt, groups, question_sheet, score


def scored(directory, long):
    keyfile, search, answers = (
        ("key_long.json", "search_long.jsonl", "answers_long_en.jsonl")
        if long
        else ("key.json", "search.jsonl", "answers_en.jsonl")
    )
    keys = {c["id"]: c for c in read(HERE / keyfile)}
    rows = lines(directory / search)
    score(rows, keys, lines(directory / answers), "en", long=long)
    return keys, [r for r in rows if r["pdf"] and r["lang"] == "en"]


def prefix_table(data, keys, full):
    wanted = {(key, h, m) for key in keys for h in (5, 10, 15) for m in PRIMARY}
    if len(data) != len(wanted) or {(r["id"], r["length"], r["method"]) for r in data} != wanted:
        raise ValueError("Missing or duplicate prefix runs")
    hits = Counter()
    for r in data:
        n = r["length"]
        if len(r["path"]) != n:
            raise ValueError("Incorrect prefix length")
        hits[n, r["method"]] += r["path"] == keys[r["id"]]["path"][:n]
    for r in full:
        hits["16–20", r["method"]] += r["exact"]
    text = [
        "| Görülen ipuçları | SQL | VectorDB | Graph | Graph Embedding |",
        "|---|---:|---:|---:|---:|",
    ]
    for h in (5, 10, 15, "16–20"):
        text.append(f"| {h} | " + " | ".join(f"{hits[h, m]}/20" for m in PRIMARY) + " |")
    return "\n".join(text)


def paired(rows):
    lookup = {(r["id"], r["method"]): r for r in rows}
    text = [
        "| Ölçüt | SQL ile karşılaştırılan | Yalnız diğer yöntem | Yalnız SQL | İkisi de doğru | İkisi de yanlış |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for field, label in [("exact", "Tam yol"), ("last_line", "Son satır"), ("success", "Tek satır")]:
        for m in ("graph", "graph_embedding"):
            pairs = Counter((r[field], lookup[r["id"], "sql"][field]) for r in rows if r["method"] == m)
            counts = " | ".join(
                str(pairs[a, b]) for a, b in [(True, False), (False, True), (True, True), (False, False)]
            )
            text.append(f"| {label} | {NAMES[m]} | {counts} |")
    return "\n".join(text)


def table(stats, bands):
    text = [
        "| Hop | Yöntem | Tam yol | Son satır | Tek satır | Arama ms | Toplam sn | Girdi | Çıktı | Girdi/doğru | Çıktı/doğru |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for band in bands:
        for method in PRIMARY:
            r = stats[band, method]
            fields = [
                band,
                NAMES[method],
                f"{r['paths']}/{r['n']}",
                f"{r['last_line_correct']}/{r['n']} ({fmt(r['last_line_pct'])}%)",
                f"{r['correct']}/{r['n']}",
                fmt(r["retrieval_ms"]),
                fmt(r["total_ms"] / 1000, 2),
                fmt(r["input_mean"]),
                fmt(r["output_mean"]),
                fmt(r["input_per_last_line_success"]),
                fmt(r["output_per_last_line_success"]),
            ]
            text.append("| " + " | ".join(fields) + " |")
    return "\n".join(text)


def publish(directory):
    keys, extra = scored(directory, True)
    question_sheet(directory, keys, "en", long=True)
    combined = extra
    if (directory / "answers_en.jsonl").exists():
        _, original = scored(directory, False)
        combined = original + extra
    if len({r["model"] for r in combined if "model" in r}) != 1:
        raise ValueError("Cannot combine different models")
    results = list(groups(combined, 1)) + list(groups(combined, 5))
    if combined is not extra:
        results.extend(groups([r for r in combined if r["hops"] >= 15], 6, origin=15))
    stats = {(r["hops"], r["method"]): r for r in results}
    with (directory / "metrics_long.csv").open("w", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=list(dict.fromkeys(k for r in results for k in r)), lineterminator="\n"
        )
        writer.writeheader()
        for r in sorted(
            results, key=lambda x: (x["group_size"], int(x["hops"].split("–")[0]), x["method"])
        ):
            writer.writerow({k: round(v, 6) if isinstance(v, float) else v for k, v in r.items()})
    bands = ["1–5", "6–10", "11–15", "16–20"] if combined is not extra else ["16–20"]
    sections = [
        "# Exp9 · Uzun İngilizce RFC zincirleri",
        "[Yöntem](../README.md) · [20 yeni soru](questions_long_en.md) · [CSV](metrics_long.csv) · [Aramalar](search_long.jsonl) · [Yanıtlar](answers_long_en.jsonl)",
        "Her beşli grupta 20 soru var. Tam yol, bütün belgelerin doğru sırada bulunmasıdır. Son satır ölçütünde modelin son satırdaki belge sırası ve yerine geçme sayısı doğru olmalı, tüm belgeler getirilmelidir. Tek satır ölçütü ayrıca ek açıklamayı reddeder.",
        "Süre ve tokenlar soru başına ortalama. Son iki sütun, başarısız denemeler dahil toplam tokenları son satırı doğru olan yanıt sayısına böler. Sıfır başarıda değer tanımsızdır (—). CSV’de katı ölçüt için de maliyetler ve SQL’e oranlar bulunur.",
        "## Aynı büyüklükteki gruplar",
        table(stats, bands),
        "## 16–20 hopta aynı soruların sonuçları",
        paired(extra),
    ]
    if (directory / "prefixes.jsonl").exists():
        sections.extend(
            [
                "## Aynı 20 soru kısaltıldığında",
                "İlk 5, 10 ve 15 ipucu için arama yeniden çalıştırıldı. Yöntemler sonraki ipuçlarını görmedi. Yalnız tam yol sayıları gösteriliyor. Kısa sürümler için modele ek çağrı yapılmadı.",
                prefix_table(lines(directory / "prefixes.jsonl"), keys, extra),
            ]
        )
    if combined is not extra:
        sections.extend(
            [
                "## 15–20 hop birlikte",
                "Bu 24 soru, önceki 15 hopluk dört soruyu da içerir. Bu satırlar diğer gruplarla toplanmamalıdır.",
                table(stats, ["15–20"]),
            ]
        )
    sections.extend(
        [
            "## Her derinlik ayrı",
            table(stats, [str(h) for h in range(15 if combined is not extra else 16, 21)]),
        ]
    )
    (directory / "report_long.md").write_text("\n\n".join(sections) + "\n", encoding="utf8")

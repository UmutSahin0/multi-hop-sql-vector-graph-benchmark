"""Offline pairing and scoring of the two language variants and four QA systems."""

import csv
from collections import defaultdict
from statistics import mean, median

from answer import HERE, PRIMARY, QUESTION, QUESTION_EN, lines, read

CONTROLS = ("sql_dense", "lex_graph", "one_dense", "many_dense")
NAMES = dict(zip(PRIMARY, ("SQL", "VectorDB", "Graph", "Graph Embedding"), strict=True))


def validate(rows, keys, answers, lang="tr", *, long=False):
    expected = {
        (key, lang, method, pdf)
        for key in keys
        for lang in (("en",) if long else ("tr", "en"))
        for pdf in ((True,) if long else (True, False))
        for method in (PRIMARY + CONTROLS if pdf else PRIMARY)
    }
    seen = {(r["id"], r["lang"], r["method"], r["pdf"]) for r in rows}
    if len(keys) != (20 if long else 60) or expected != seen or len(rows) != len(expected):
        raise ValueError(f"Need {len(expected)} unique paired search results")
    pairs = {(a["id"], a["method"]) for a in answers}
    if pairs != {(key, method) for key in keys for method in PRIMARY} or len(answers) != len(keys) * len(
        PRIMARY
    ):
        raise ValueError(f"Need {len(keys) * len(PRIMARY)} unique {lang} model answers")
    if any(a.get("lang", "tr") != lang for a in answers):
        raise ValueError(f"Wrong answer language for {lang}")
    if len({a["model"] for a in answers}) != 1:
        raise ValueError("Mixed answer models")
    for a in answers:
        if min(a["input"], a["output"], a["model_ms"]) < 0:
            raise ValueError("Negative usage")
    for r in rows:
        hops = keys[r["id"]]["hops"]
        if len(r["path"]) != hops or len(r["pages"]) != hops or r["retrieval_ms"] < 0:
            raise ValueError("Search length or timing error")
        if not r["pdf"] and any(r["pages"]):
            raise ValueError("PDF in catalogue-only condition")


def score(rows, keys, answers, lang="tr", *, long=False):
    validate(rows, keys, answers, lang, long=long)
    lookup = {(a["id"], a["method"]): a for a in answers}
    for r in rows:
        key = keys[r["id"]]
        r["hops"] = key["hops"]
        r["exact"] = r["path"] == key["path"]
        r["hits"] = sum(x == y for x, y in zip(r["path"], key["path"], strict=True))
        if r["lang"] == lang and r["pdf"] and r["method"] in PRIMARY:
            a = lookup[r["id"], r["method"]]
            r.update(a)
            values = [x.strip().removeprefix("RFC").strip() for x in a["answer"].split("|")]
            r["match"] = a["stop"] == "end_turn" and values == key["answer"]
            r["success"] = r["match"] and set(key["path"]).issubset(r["path"])
            last = (a["answer"] or "?").splitlines()[-1]
            r["last_line"] = (
                a["stop"] == "end_turn"
                and set(key["path"]).issubset(r["path"])
                and [x.strip().removeprefix("RFC").strip() for x in last.split("|")] == key["answer"]
            )
            r["total_ms"] = r["retrieval_ms"] + a["model_ms"]


def ratio(num, den):
    return num / den if den else None


def metrics(block):
    wins = [r for r in block if r.get("success")]
    n = len(block)
    out = {
        "n": n,
        "paths": sum(r["exact"] for r in block),
        "path_pct": 100 * mean(r["exact"] for r in block),
        "position_pct": 100 * sum(r["hits"] for r in block) / sum(r["hops"] for r in block),
        "retrieval_ms": mean(r["retrieval_ms"] for r in block),
        "median_retrieval_ms": median(r["retrieval_ms"] for r in block),
        "text_queries": sum(r["text_queries"] for r in block),
        "node_queries": sum(r["node_queries"] for r in block),
        "pdf_positions": sum(sum(bool(p) for p in r["pages"]) for r in block),
    }
    if "success" in block[0]:
        out.update(
            correct=len(wins),
            last_line_correct=sum(r["last_line"] for r in block),
            accuracy_pct=100 * len(wins) / n,
            answer_pct=100 * mean(r["match"] for r in block),
            last_line_pct=100 * mean(r["last_line"] for r in block),
            total_ms=mean(r["total_ms"] for r in block),
            model_ms=mean(r["model_ms"] for r in block),
        )
        for unit in ("input", "output"):
            total = sum(r[unit] for r in block)
            out[unit + "_total"] = total
            out[unit + "_mean"] = total / n
            out[unit + "_per_success"] = ratio(total, len(wins))
            out[unit + "_per_last_line_success"] = ratio(total, out["last_line_correct"])
            out[unit + "_correct_only"] = ratio(sum(r[unit] for r in wins), len(wins))
    return out


def groups(rows, size, origin=1):
    blocks = defaultdict(list)
    for r in rows:
        start = origin + ((r["hops"] - origin) // size) * size
        blocks[start, r["lang"], r["pdf"], r["method"]].append(r)
    for (start, lang, pdf, method), block in blocks.items():
        sql = metrics(blocks[start, lang, pdf, "sql"])
        result = metrics(block)
        for col in ("retrieval_ms", "total_ms", "input_mean", "output_mean", "accuracy_pct"):
            if col in result:
                result[col + "_vs_sql"] = ratio(result[col], sql[col])
        label = str(start) if size == 1 else f"{start}–{start + size - 1}"
        yield {"group_size": size, "hops": label, "lang": lang, "pdf": pdf, "method": method, **result}


def fmt(x, places=1):
    return f"{x:.{places}f}" if x is not None else "—"


def table(stats, size, lang="tr"):
    result = [
        "| Hop | Yöntem | Tam yol | Adım % | Yanıt başarısı | Arama ms | Toplam sn (×SQL) | Girdi (×SQL) | Çıktı (×SQL) | Girdi/doğru | Çıktı/doğru |",
        "|---:|:---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for h in range(1, 16, size):
        for method in PRIMARY:
            r = stats[size, h, lang, True, method]

            def relative(field, scale=1, row=r):
                return f"{fmt(row[field] / scale, 2)} ({fmt(row[field + '_vs_sql'], 2)}×)"

            fields = [
                r["hops"],
                NAMES[method],
                f"{r['paths']}/{r['n']}",
                fmt(r["position_pct"]),
                f"{r['correct']}/{r['n']} ({fmt(r['accuracy_pct'])}%)",
                fmt(r["retrieval_ms"], 2),
                relative("total_ms", 1000),
                relative("input_mean"),
                relative("output_mean"),
                fmt(r["input_per_success"]),
                fmt(r["output_per_success"]),
            ]
            result.append("| " + " | ".join(fields) + " |")
    return "\n".join(result)


def comparisons(rows):
    paired = {(r["lang"], r["method"], r["pdf"], r["id"]): r for r in rows}
    text = [
        "| Dil | Değişiklik | Önce | Sonra | Kazanılan | Kaybedilen |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for lang in ("tr", "en"):
        for base, after, before_pdf, label in [
            ("one_dense", "many_dense", True, "Tek sorgudan adım başına vektör sorgusuna"),
            ("vector", "graph", True, "Metin vektörlerine bağlantı denetimi ekleme"),
            ("graph", "graph_embedding", True, "Düğüm vektörleriyle yeniden arama"),
            ("sql", "sql_dense", True, "SQL’de FTS yerine E5 ile aday seçimi"),
            ("sql_dense", "graph", True, "Aynı E5 adaylarıyla SQL’den grafa"),
            *[(m, m, False, "PDF ekleme / " + NAMES[m]) for m in PRIMARY],
        ]:
            pairs = [
                (r["exact"], paired[lang, after, True, r["id"]]["exact"])
                for r in rows
                if r["method"] == base and r["lang"] == lang and r["pdf"] == before_pdf
            ]
            wins = sum(not a and b for a, b in pairs)
            losses = sum(a and not b for a, b in pairs)
            text.append(
                f"| {lang.upper()} | {label} | {sum(a for a, b in pairs)}/60 | "
                f"{sum(b for a, b in pairs)}/60 | {wins} | {losses} |"
            )
    return "\n".join(text)


def intensity(stats):
    text = [
        "| Dil | Hop | Tek sorgu | Adım başına | Tek sorgu ms | Adım başına ms | Graph | Graph Embedding |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for lang in ("tr", "en"):
        for start in (1, 6, 11):
            a, b, g, n = [
                stats[5, start, lang, True, method]
                for method in ("one_dense", "many_dense", "graph", "graph_embedding")
            ]
            text.append(
                f"| {lang.upper()} | {a['hops']} | {a['paths']}/20 | {b['paths']}/20 | "
                f"{fmt(a['retrieval_ms'])} | {fmt(b['retrieval_ms'])} | {g['paths']}/20 | {n['paths']}/20 |"
            )
    return "\n".join(text)


def question_sheet(directory, keys, lang, *, long=False):
    en = lang == "en"
    content = (
        ["# 60 RFC questions", QUESTION_EN, "Each numbered list describes one chain."]
        if en
        else ["# 60 RFC sorusu", QUESTION, "Her başlığın altındaki ipuçları bir soruya aittir."]
    )
    if long:
        content[0] = "# 20 RFC questions · 16–20 hops"
    for case in read(HERE / ("questions_long.json" if long else "questions.json")):
        content.append(f"## {case['id']} · {case['hops']} hop")
        content.append("\n".join(f"{i}. {hint}" for i, hint in enumerate(case[lang], 1)))
        key = keys[case["id"]]
        refs = ", ".join(
            f"[{doc}](https://www.rfc-editor.org/info/{doc.lower()})" for doc in key["path"]
        )
        title = "Answer and sources" if en else "Cevap ve kaynaklar"
        label = (
            "Adjacent pairs with an obsoletes link"
            if en
            else "Birbirinin yerine geçen komşu çift sayısı"
        )
        content.append(
            f"<details><summary>{title}</summary>\n\n{refs}\n\n{label} **{key['answer'][-1]}**.\n\n</details>"
        )
    name = "questions_en.md" if en else "questions.md"
    if long:
        name = "questions_long_en.md"
    (directory / name).write_text("\n\n".join(content) + "\n", encoding="utf8")


def languages(stats):
    result = [
        "| Hop | Yöntem | TR tam yol | EN tam yol | TR tam yanıt | EN tam yanıt | Yanıt farkı (puan) | TR son satır | EN son satır |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for size in (5, 15):
        for start in range(1, 16, size):
            for method in PRIMARY:
                tr, en = (stats[size, start, lang, True, method] for lang in ("tr", "en"))
                delta = en["accuracy_pct"] - tr["accuracy_pct"]
                result.append(
                    f"| {tr['hops']} | {NAMES[method]} | {tr['paths']}/{tr['n']} | {en['paths']}/{en['n']} "
                    f"| {tr['correct']}/{tr['n']} | {en['correct']}/{en['n']} | {delta:+.1f} "
                    f"| {tr['last_line_correct']}/{tr['n']} | {en['last_line_correct']}/{en['n']} |"
                )
    return "\n".join(result)


def publish(directory):
    keys = {c["id"]: c for c in read(HERE / "key.json")}
    rows = lines(directory / "search.jsonl")
    files = {"en": "answers_en.jsonl", "tr": "answers.jsonl"}
    langs = [lang for lang, name in files.items() if (directory / name).exists()]
    if not langs:
        raise ValueError("Run answer in at least one language before report")
    for lang in langs:
        score(rows, keys, lines(directory / files[lang]), lang)
        question_sheet(directory, keys, lang)
    if len({r["model"] for r in rows if "model" in r}) != 1:
        raise ValueError("Different models across languages")
    stats = {
        (r["group_size"], int(r["hops"].split("–")[0]), r["lang"], r["pdf"], r["method"]): r
        for size in (15, 5, 1)
        for r in groups(rows, size)
    }
    records = sorted(
        stats.values(),
        key=lambda r: (r["group_size"], int(r["hops"].split("–")[0]), r["lang"], r["pdf"], r["method"]),
    )
    with (directory / "metrics.csv").open("w", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=list(dict.fromkeys(k for r in records for k in r)), lineterminator="\n"
        )
        writer.writeheader()
        for r in records:
            writer.writerow({k: round(v, 6) if isinstance(v, float) else v for k, v in r.items()})
    sections = [
        "# Exp9 · RFC zincirleri",
        "[Yöntem](../README.md) · [CSV](metrics.csv) · [Aramalar](search.jsonl)",
        "Tam yol, tüm RFC kodlarının doğru sırada getirildiği soru sayısıdır. Adım yüzdesi, sırası doğru kodların tüm adımlara oranıdır. Yanıt başarısı, tüm gerekli kayıtlar getirildiğinde modelin sırayı ve yerine geçme sayısını doğru vermesini gerektirir.",
        "Süreler ve tokenlar soru başına ortalamadır. Parantezdeki çarpan aynı gruptaki SQL ortalamasına göredir. Son iki sütun başarısız denemeler dahil tüm tokenları doğru yanıt sayısına böler. Doğru yanıt yoksa sonuç tanımsızdır (—).",
    ]
    if len(langs) == 2:
        sections.extend(
            [
                "## Aynı sorularda Türkçe ve İngilizce",
                "Her grupta yöntem başına 20 soru vardır. Fark, İngilizce başarı oranından Türkçe oran çıkarılarak hesaplandı. Son satır ölçütü ek açıklamaları yok sayar. Ana ölçüt yanıtın tamamını değerlendirir.",
                languages(stats),
            ]
        )
    names = {"tr": "Türkçe", "en": "İngilizce"}
    for lang in langs:
        suffix = "_en" if lang == "en" else ""
        extras = sum(1 for r in rows if r["lang"] == lang and r.get("last_line") and not r["success"])
        sections.extend(
            [
                f"## {names[lang]} sorular ve PDF içeren indeks",
                f"[Sorular](questions{suffix}.md) · [Model çıktıları]({files[lang]})",
                f"Yalnızca son satır puanlandığında 240 denemede {extras} ek yanıt doğru sayılıyor. Süre ve başarı başına token tablolarında tek satır kuralı korunuyor.",
                table(stats, 15, lang),
                f"### {names[lang]} derinlik grupları",
                table(stats, 5, lang),
            ]
        )
    sections.extend(
        [
            "## Aynı sorularda arama yöntemi değişince",
            "Yalnızca tam yollar sayıldı. İlk satırda her iki seçenek de FTS ve graf kullanıyor. Değişen tek unsur metin vektörü sorgularının sayısı ve kapsamıdır. PDF karşılaştırmasında katalog iki koşulda da açıktır.",
            comparisons(rows),
            "## Yoğun arama hangi derinlikte işe yaradı?",
            "İlk iki sonuç sütunu aynı sözcük aramasını bir veya çok sayıda E5 sorgusuyla birleştirir. Son iki sütunda sözcük araması yoktur. Her hücrede eksiksiz getirilen zincirler sayılır.",
            intensity(stats),
        ]
    )
    for lang in langs:
        sections.extend([f"## {names[lang]} sonuçları her hop için ayrı", table(stats, 1, lang)])
    (directory / "report.md").write_text("\n\n".join(sections) + "\n", encoding="utf8")

"""Generate tables without an API or database."""

from results_erp import METHODS, NAMES, aggregate, write_csv


def fmt(n):
    return "—" if n is None else f"{n:.0f}"


def render(rows, answers, folder):
    folder.mkdir(exist_ok=True, parents=True)
    stats = aggregate(rows)
    write_csv(folder / "observations.csv", rows)
    write_csv(folder / "metrics.csv", stats)
    total = len(rows) // 4
    out = [
        "# Exp11 · Üretim kayıtlarından yanıt bulma",
        "",
        "[Deney düzeni](../BENCHMARK.md) · [Metrikler](metrics.csv) · [Soru bazında](observations.csv) · [Ham koşu](snapshot.json.gz)",
        "",
        f"{total} soru, {len(rows)} arama ve aynı girdiler birleştirildikten sonra {len(answers)} Claude Haiku 5.5 yanıtı. Her adımda en fazla iki aday tutuldu. Tüm yüzdeler o satırdaki soru sayısı üzerinden hesaplandı.",
        "",
        "Doğru cevap sonucun eşleşmesidir. Tüm kanıt, gereken kayıtların tamamının model girdisine girdiğini gösterir. Doğru yol, modelin servis ve besleyici seçimleriyle ulaştığı sıranın eşleşmesidir. İkisi doğru sütunu hem doğru cevap hem de doğru yol gerektirir.",
        "",
        "## Sonuç ve kanıt",
        "",
        "| Hop | Yöntem | Doğru cevap | Başarı | Tüm kanıt | Doğru yol | İkisi doğru |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    main = [s for s in stats if s["group"] in ("band", "all")]
    for s in main:
        out.append(
            f"| {s['value']} | {NAMES[s['method']]} | {s['correct']}/{s['n']} | %{s['correct_pct']:.2f} | %{s['covered_pct']:.2f} | %{s['traced_pct']:.2f} | %{s['supported_pct']:.2f} |"
        )
    out.extend(
        [
            "",
            "## Soru başına süre ve token kullanımı",
            "",
            "Toplam süre, arama ve model süresinin toplamıdır. Son iki sütunda başarısız denemeler dahil toplam tokenlar doğru cevap sayısına bölünür. Yalnızca doğru çağrıların ortalaması ve SQL’e oranlar CSV’de bulunur.",
            "",
            "| Hop | Yöntem | Arama ms | Toplam sn | Girdi | Çıktı | Girdi/doğru | Çıktı/doğru |",
            "|---|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for s in main:
        out.append(
            f"| {s['value']} | {NAMES[s['method']]} | {s['retrieval_ms']:.2f} | {s['total_ms'] / 1000:.3f} | {s['input']:.1f} | {s['output']:.1f} | {fmt(s['input_per_success'])} | {fmt(s['output_per_success'])} |"
        )
    out.extend(
        [
            "",
            "## Aynı sorularda SQL ile fark",
            "",
            "| Karşılaştırılan yöntem | Yalnız yöntem doğru | Yalnız SQL doğru | İkisi de doğru | İkisi de yanlış | Graph ile aynı girdi |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    idx = {(r["id"], r["method"]): r for r in rows}
    for m in METHODS:
        block = [r for r in rows if r["method"] == m]
        pairs = [(r["correct"], idx[r["id"], "sql"]["correct"]) for r in block]
        same = sum(r["prompt"] == idx[r["id"], "graph"]["prompt"] for r in block)
        out.append(
            f"| {NAMES[m]} | {pairs.count((1, 0))} | {pairs.count((0, 1))} | {pairs.count((1, 1))} | {pairs.count((0, 0))} | {same}/{len(block)} |"
        )
    out.extend(
        [
            "",
            "## Aday sınırının etkisi",
            "",
            "Tabloda tüm gerekli kayıtları getiren aramaların yüzdesi var. Yalnızca iki adaylı koşuda model yanıtı alındı. Daha geniş arama daha çok belge döndürür. Son iki sütun ortalama kayıt sayısını gösterir.",
            "",
            "| Hop | Yöntem | 1 | 2 | 4 | 8 | 16 | Kayıt (2) | Kayıt (16) |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for s in main:
        cells = " | ".join(f"%{s[f'coverage_at_{w}_pct']:.1f}" for w in [1, 2, 4, 8, 16])
        out.append(
            f"| {s['value']} | {NAMES[s['method']]} | {cells} | {s['records_at_2']:.1f} | {s['records_at_16']:.1f} |"
        )
    out.extend(
        [
            "",
            "## 16–20 hopta metin kararları",
            "",
            "İki kararlı vakalarda servis kaydı ve sözleşme maddesi seçilir. Diğerlerinde hangi üretim girdisinin kusurla ilişkili olduğuna da karar verilir.",
            "",
            "| Karar | Yöntem | Vaka | Tüm kanıt | Doğru cevap | Cevap ve yol doğru | Tüm kanıt (8 aday) |",
            "|---|---|---:|---:|---:|---:|---:|",
        ]
    )
    for few in (True, False):
        for m in METHODS:
            rs = [
                r
                for r in rows
                if r["method"] == m and r["hops"] >= 16 and (r["semantic_steps"] == 2) == few
            ]
            cells = " | ".join(
                str(sum(r[k] for r in rs)) for k in ("covered", "correct", "supported", "coverage_at_8")
            )
            out.append(f"| {'2' if few else '>2'} | {NAMES[m]} | {len(rs)} | {cells} |")
    out.extend(
        [
            "",
            "## Her derinlikte doğru cevap",
            "",
            "| Hop | Soru | SQL | VectorDB | Graph | Graph Embedding |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for h in range(1, 21):
        ss = [s for s in stats if s["group"] == "hop" and s["value"] == str(h)]
        cells = " | ".join(f"{s['correct']} (%{s['correct_pct']:.1f})" for s in ss)
        out.append(f"| {h} | {ss[0]['n']} | {cells} |")
    out.extend(
        [
            "",
            "## Kullanım kaydı",
            "",
            f"Ana koşuda API toplam {sum(a['input'] for a in answers):,} girdi ve {sum(a['output'] for a in answers):,} çıktı tokenı bildirdi. Aynı girdi bir kez çalıştırıldı. Yöntem tabloları tek başına çalıştırmanın tahmini maliyeti için bu çağrının tüm kullanımını ilgili her yönteme yazar. Satırlar faturayı hesaplamak için toplanmamalıdır.",
            "",
            "| Yöntem | BM25 karşılaştırması | Metin vektörü karşılaştırması | Düğüm vektörü sorgusu |",
            "|---|---:|---:|---:|",
        ]
    )
    for m in METHODS:
        counts = [
            sum(r[k] for r in rows if r["method"] == m)
            for k in ("lexical_queries", "text_queries", "node_queries")
        ]
        out.append(f"| {NAMES[m]} | " + " | ".join(map(str, counts)) + " |")
    (folder / "report.md").write_text("\n".join(out) + "\n", encoding="utf8")

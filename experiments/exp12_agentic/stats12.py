"""Matched offline analysis. A complete independent block contributes one effect."""

import csv
import math
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
from statistics import mean

import numpy as np
from scipy.optimize import brentq
from scipy.stats import nct, t

BLOCKS = 120
DEPTHS = (10, 20)
FORKS = (0, 3)
METHODS = ("sql", "vector", "graph", "graph_embedding")
PAIRS = (("graph", "sql"), ("graph_embedding", "graph"), ("vector", "sql"))
FLAGS = ("strict", "correct", "covered", "traced", "inputs_ok")
COUNTS = ("input", "output", "calls", "text_queries", "node_queries")
TIMES = ("retrieval_ms", "total_ms")
TARGET = 0.15
DF = BLOCKS - 1
CRITICAL = float(t.ppf(0.975, DF))
BOOT_SEED = 12817
BOOT_DRAWS = 10000


def _csv(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def precision_plan():
    """Two-sided noncentral t planning model. SD refers to paired block interactions."""

    def power(ncp):
        return float(nct.sf(CRITICAL, DF, ncp) + nct.cdf(-CRITICAL, DF, ncp))

    scale = math.sqrt(BLOCKS)
    standardized = brentq(lambda nc: power(nc) - 0.80, 0, 5) / scale
    threshold = TARGET / standardized
    return [
        {
            "blocks": BLOCKS,
            "assumed_sd": sd,
            "ci95_half_width_pp": 100 * CRITICAL * sd / scale,
            "mde80_pp": 100 * standardized * sd,
            "target_pp": 100 * TARGET,
            "power_at_target": power(TARGET * scale / sd),
            "max_sd_for_target_at_80pct": threshold,
        }
        for sd in (0.35, 0.5, threshold, 0.7, 1.0, 2.0)
    ]


def write_plan(out: Path):
    """No outcomes needed. Never use post-hoc power to gate publication."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    plan = precision_plan()
    _csv(out / "precision.csv", plan)
    return plan


def _checked(rows):
    cells = {}
    cases = {}
    for row in rows:
        b, h, f, m = (row[k] for k in ("block", "hops", "forks", "method"))
        key = (b, h, f, m)
        if type(b) is not int or h not in DEPTHS or f not in FORKS or m not in METHODS:
            raise ValueError(f"Unknown condition {key}")
        if key in cells:
            raise ValueError(f"Duplicate assignment {key}")
        q = row["id"]
        if not isinstance(q, str) or not q.strip() or cases.setdefault(key[:3], q) != q:
            raise ValueError(f"Unpaired question {key}")
        if not isinstance(row["status"], str) or not row["status"].strip():
            raise ValueError(f"Missing status {key}")
        if any(type(row[k]) not in (bool, int) or row[k] not in (0, 1) for k in FLAGS):
            raise ValueError(f"Nonbinary score {key}")
        if row["strict"] and not all(row[k] for k in FLAGS):
            raise ValueError(f"Inconsistent strict success {key}")
        if any(type(row[k]) is not int or row[k] < 0 for k in COUNTS):
            raise ValueError(f"Invalid count {key}")
        if any(
            type(row[k]) not in (float, int) or not math.isfinite(row[k]) or row[k] < 0 for k in TIMES
        ):
            raise ValueError(f"Invalid timing {key}")
        if row["total_ms"] + 0.001 < row["retrieval_ms"]:
            raise ValueError(f"Total time below retrieval time {key}")
        cells[key] = row
    blocks = sorted({b for b, *_ in cells})
    if len(blocks) != BLOCKS or set(cells) != set(product(blocks, DEPTHS, FORKS, METHODS)):
        raise ValueError("Expected 120 complete paired blocks, including failures")
    if len(set(cases.values())) != len(cases):
        raise ValueError("Reused question ID")
    return cells, blocks


def _ratio(a, b):
    return None if a is None or not b else a / b


def _usage(group):
    wins = [r for r in group if r["strict"]]
    result = {"n": len(group), "strict_n": len(wins)}
    for k in FLAGS:
        result[k + "_pct"] = 100 * mean(int(row[k]) for row in group)
    for k in COUNTS + TIMES:
        total = sum(row[k] for row in group)
        result[k + "_sum"] = total
        result[k + "_mean"] = total / len(group)
        if k in ("input", "output"):
            result[k + "_per_strict"] = _ratio(total, len(wins))
            result[k + "_strict_only"] = _ratio(sum(row[k] for row in wins), len(wins))
    return result


def _metrics(cells):
    groups = defaultdict(list)
    for (_, h, f, m), row in sorted(cells.items()):
        for depth, forks in [(h, f), (h, "all"), ("all", f), ("all", "all")]:
            groups[depth, forks, m].append(row)
    for (depth, forks, method), group in groups.items():
        result = _usage(group)
        baseline = _usage(groups[depth, forks, "sql"])
        for k in (
            "strict_pct",
            "input_mean",
            "output_mean",
            "retrieval_ms_mean",
            "total_ms_mean",
            "input_per_strict",
            "output_per_strict",
        ):
            result[k + "_vs_sql"] = _ratio(result[k], baseline[k])
        yield {"hops": depth, "forks": forks, "method": method, **result}


def _change(cells, b, f, m):
    return int(cells[b, 20, f, m]["strict"]) - int(cells[b, 10, f, m]["strict"])


def _contrasts(cells, blocks):
    # Drawing block effects is equivalent to resampling the 16 rows together.
    draws = np.random.default_rng(BOOT_SEED).integers(0, BLOCKS, (BOOT_DRAWS, BLOCKS))
    details, comparisons = [], []
    for method, ref in PAIRS:
        label = method + "_minus_" + ref
        contributions = []
        for b in blocks:
            simple = [_change(cells, b, f, method) - _change(cells, b, f, ref) for f in FORKS]
            score = mean(simple)
            contributions.append([score, *simple])
            details.append(
                {"contrast": label, "block": b, "mean": score, "forks0": simple[0], "forks3": simple[1]}
            )
        for forks, values in zip(("all", *FORKS), np.asarray(contributions).T, strict=True):
            est = float(values.mean())
            sd = float(values.std(ddof=1))
            half = CRITICAL * sd / math.sqrt(BLOCKS)
            lower, upper = np.quantile(values[draws].mean(axis=1), [0.025, 0.975])
            # A constant observed effect cannot justify a zero-width interval.
            # Each independent block score lies in [-2,2].
            if not sd:
                half = math.sqrt(8 * math.log(40) / BLOCKS)
            comparisons.append(
                {
                    "contrast": label,
                    "forks": forks,
                    "role": "primary" if (method, ref) == PAIRS[0] and forks == "all" else "exploratory",
                    "blocks": BLOCKS,
                    "effect_pp": 100 * est,
                    "block_sd": sd,
                    "ci_method": "paired_t" if sd else "hoeffding",
                    "ci95_low_pp": 100 * max(-2, est - half),
                    "ci95_high_pp": 100 * min(2, est + half),
                    "boot95_low_pp": float(100 * lower) if sd else None,
                    "boot95_high_pp": float(100 * upper) if sd else None,
                    "positive_blocks": int((values > 0).sum()),
                    "negative_blocks": int((values < 0).sum()),
                    "tied_blocks": int((values == 0).sum()),
                }
            )
    return comparisons, details


def summarize(rows, out: Path):
    """Full paired test only. All failures count in both accuracy and usage."""
    cells, blocks = _checked(rows)
    out = Path(out)
    write_plan(out)
    metrics = list(_metrics(cells))
    _csv(out / "metrics.csv", metrics)
    comparisons, details = _contrasts(cells, blocks)
    _csv(out / "contrasts.csv", comparisons)
    _csv(out / "block_effects.csv", details)
    counts = Counter((h, f, m, r["status"]) for (_, h, f, m), r in cells.items())
    _csv(
        out / "statuses.csv",
        [
            {"hops": h, "forks": f, "method": m, "status": status, "n": n}
            for (h, f, m, status), n in sorted(counts.items())
        ],
    )
    report = [
        "# Exp12 · Derinliğin etkisi",
        "",
        (
            "Her blokta 20 ve 10 hop arasındaki tam başarı farkı hesaplanır. İkinci yöntemin farkı "
            "ilkinden çıkarılır. İki dallanma düzeyi eşit ağırlık alır. Pozitif değer, derinlik "
            "arttığında ilk yöntemin göreli konumunun iyileştiğini gösterir."
        ),
        "",
        "| Yöntem farkı | Değişim (yüzde puan) | %95 aralık |",
        "|---|---:|---:|",
    ]
    for row in comparisons:
        if row["forks"] == "all":
            report.append(
                f"| {row['contrast']} | {row['effect_pp']:+.2f} | "
                f"[{row['ci95_low_pp']:.2f}, {row['ci95_high_pp']:.2f}] |"
            )
    report.extend(
        [
            "",
            (
                "Birincil karşılaştırma Graph ile SQL arasındadır. Diğer karşılaştırmalar keşif amaçlıdır. "
                "Pratik önem eşiği 15 yüzde puandır. Sıfırı içeren bir aralık tek başına eşdeğerlik göstermez."
            ),
            "",
            (
                "120 bağımsız blok varsayımıyla eşleştirilmiş t aralığı kullanılır. Örneklem varyansı "
                "sıfırsa Hoeffding sınırı kullanılır. Duyarlılık analizinde 10.000 kez bloklar bütün olarak "
                "yeniden örneklenir. Tekrarlanan model çağrıları bağımsız gözlem sayılmaz."
            ),
            "",
            (
                "[Ölçümler](metrics.csv) · [Karşılaştırmalar](contrasts.csv) · [Bloklar](block_effects.csv) · "
                "[Durumlar](statuses.csv) · [Planlama](precision.csv)"
            ),
            "",
            (
                "Başarısız denemeler paydada kalır. per_strict sütunları tüm tokenları tam başarı sayısına "
                "böler. strict_only yalnız başarılı denemelerin ortalamasıdır. Tanımsız oranlar boş bırakılır."
            ),
        ]
    )
    report.extend(
        [
            "",
            "## Derinlik ve dallanma düzeyine göre",
            "",
            "| Hop | Çift giriş | Yöntem | Tam başarı | Yanıt | Arama ms | Toplam sn | Girdi | Çıktı | Girdi/başarı | Çıktı/başarı |",
            "|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for h, f, m in product(DEPTHS, FORKS, METHODS):
        r = next(s for s in metrics if (s["hops"], s["forks"], s["method"]) == (h, f, m))
        costs = " | ".join(
            "—" if x is None else f"{x:.1f}" for x in (r["input_per_strict"], r["output_per_strict"])
        )
        report.append(
            f"| {h} | {f} | {m} | {r['strict_n']}/{r['n']} (%{r['strict_pct']:.1f}) | "
            f"%{r['correct_pct']:.1f} | {r['retrieval_ms_mean']:.2f} | {r['total_ms_mean'] / 1000:.2f} | "
            f"{r['input_mean']:.1f} | {r['output_mean']:.1f} | {costs} |"
        )
    (out / "analysis.md").write_text("\n".join(report) + "\n", encoding="utf8")
    return comparisons[0]

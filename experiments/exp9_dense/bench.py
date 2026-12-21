"""Exp9. Answer issues 240 billed requests per language, or 80 with --long."""

import argparse
import os
from pathlib import Path

from answer import HERE, expected, read


def verify(long=False):
    from archive import build_graph, load, snippets
    from select_paths import verify as check_paths

    db, records = load()
    graph = build_graph(records)
    key = read(HERE / ("key_long.json" if long else "key.json"))
    check_paths(graph, key, range(16, 21) if long else range(1, 16))
    for case in key:
        if expected(case["path"], records) != case["answer"]:
            raise ValueError(case["id"])
    print(
        f"{len(records)} RFCs, {graph.number_of_edges()} links, "
        f"{sum(1 for _ in snippets(db, records))} texts, {len(key)} unique shortest paths"
    )
    db.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action", nargs="?", choices=["verify", "search", "answer", "report", "prefixes"]
    )
    parser.add_argument("--long", action="store_true", help="English extension, 16 to 20 hops")
    parser.add_argument("--directory", type=Path, help="Input/output directory, relative to repo root")
    parser.add_argument("--lang", choices=("tr", "en"), help="Language for answer (default: tr)")
    args = parser.parse_args()
    if args.lang and args.action != "answer":
        parser.error("--lang is only used by answer")
    if args.long and args.lang == "tr":
        parser.error("--long is English only")
    if not args.action:
        parser.print_help()
        return
    directory = args.directory or HERE / ("results" if args.action == "report" else "runs")
    if args.action == "verify":
        verify(args.long)
    elif args.action in ("search", "prefixes"):
        os.environ.setdefault("OMP_NUM_THREADS", "4")
        os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
        if args.action == "prefixes":
            from prefixes import run

            run(directory / "prefixes.jsonl")
        else:
            from retrieve import benchmark

            benchmark(directory / ("search_long.jsonl" if args.long else "search.jsonl"), long=args.long)
    elif args.action == "answer":
        from answer import run

        run(directory, args.lang or ("en" if args.long else "tr"), long=args.long)
    elif args.long:
        from long_report import publish

        publish(directory)
    else:
        from report import publish

        publish(directory)


if __name__ == "__main__":
    main()

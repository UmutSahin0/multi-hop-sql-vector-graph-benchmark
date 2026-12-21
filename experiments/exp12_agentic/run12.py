"""Run a reviewed protocol only. Inference is separated from all scoring."""

import argparse
import hashlib
import json
import os
import random
import secrets
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from agent12 import METHODS, attempt, invoke

HERE = Path(__file__).resolve().parent
DEV = HERE / "runs" / "dev"
TEST = HERE / "runs" / "test"


def read(p):
    return json.loads(p.read_text(encoding="utf8"))


def write(p, data):
    with p.open("x", encoding="utf8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)


def protocol_hash():
    files = sorted(
        [
            *HERE.glob("*.py"),
            HERE / "PLAN.md",
            *(
                HERE.parent / "exp11_erp" / k
                for k in ("forms.py", "schema.sql", "derive.py", "build.py")
            ),
        ]
    )
    h = hashlib.sha256()
    for f in files:
        h.update(f.name.encode())
        h.update(f.read_bytes())
    return h.hexdigest()


def fingerprint(folder):
    h = hashlib.sha256(protocol_hash().encode())
    for f in [
        folder / "key.json",
        folder / "questions.json",
        folder / "erp.sqlite",
        *sorted((folder / "derived").iterdir()),
    ]:
        h.update(f.name.encode())
        with f.open("rb") as src:
            h.update(hashlib.file_digest(src, "sha256").digest())
    return h.hexdigest()


def isolated(client, store, folder, k, m, q):
    journal = folder / "sessions" / f"{k}-{m}.log"
    with journal.open("x", encoding="utf8") as f:

        def send(request, left):
            reply = invoke(client, request, left)
            f.write(json.dumps(reply) + "\n")
            f.flush()
            return reply

        return attempt(store, m, q, send)


def chosen(folder, pilot=False):
    tasks = read(folder / "questions.json")
    if pilot:
        # The scheduler uses block membership only, never answer-dependent sampling.
        keys = read(folder / "key.json")
        tasks = [q for q in tasks if keys[q["id"]]["block"] in (0, 1)]
    jobs = [(q["id"], q["question"], m) for q in tasks for m in METHODS]
    random.Random(4573).shuffle(jobs)
    return jobs


def run(folder, jobs, workers):
    from anthropic import Anthropic, APIError
    from dotenv import load_dotenv

    from stores import Stores

    load_dotenv(HERE.parents[1] / ".env")
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise RuntimeError("Missing ANTHROPIC_API_KEY")
    output = folder / "sessions"
    output.mkdir(exist_ok=True)
    stamp = folder / "protocol.sha256"
    if stamp.exists() and stamp.read_text() != fingerprint(folder):
        raise RuntimeError("Protocol has changed. Do not mix runs.")
    stamp.write_text(fingerprint(folder))
    store = Stores(folder)
    store.warmup()
    todo = [(k, q, m) for k, q, m in jobs if not (output / f"{k}-{m}.json").exists()]
    if any((output / f"{k}-{m}.log").exists() for k, q, m in todo):
        raise RuntimeError("Unfinished paid session. Review its journal before any retry.")
    print(len(todo), "independent sessions to run")
    with Anthropic(max_retries=0) as client, ThreadPoolExecutor(max_workers=workers) as pool:
        for i in range(0, len(todo), workers):
            batch = {
                pool.submit(isolated, client, store, folder, k, m, q): (k, m)
                for k, q, m in todo[i : i + workers]
            }
            errors = []
            for ft in as_completed(batch):
                k, m = batch[ft]
                try:
                    result = ft.result()
                except APIError as exc:
                    errors.append((k, m, type(exc).__name__))
                    continue
                write(output / f"{k}-{m}.json", {"id": k, **result})
            if errors:
                raise RuntimeError(f"Infrastructure error, stop and investigate: {errors}")
            print(i + len(batch), "/", len(todo))


def score(folder, jobs):
    from agent12 import MODEL, show
    from grading import Grader

    if (folder / "protocol.sha256").read_text() != fingerprint(folder):
        raise ValueError("Protocol or source changed")
    grader = Grader(folder)
    keys = read(folder / "key.json")
    ids = set()
    rows = []
    for k, q, m in jobs:
        trial = read(folder / "sessions" / f"{k}-{m}.json")
        if (trial["id"], trial["question"], trial["method"]) != (k, q, m):
            raise ValueError("Wrong assignment")
        replies = [event["reply"] for event in trial["turns"]]
        journal = (folder / "sessions" / f"{k}-{m}.log").read_text(encoding="utf8").splitlines()
        if (
            list(map(json.loads, journal)) != replies
            or len(replies) != trial["calls"]
            or any(sum(r[tag] for r in replies) != trial[tag] for tag in ("input", "output"))
        ):
            raise ValueError("Usage or response mismatch")
        if trial["status"] in ("submit", "give_up"):
            last = [a for a in replies[-1]["content"] if a["type"] == "tool_use"]
            if (
                len(last) != 1
                or last[0]["name"] != trial["status"]
                or (trial["status"] == "submit" and last[0]["input"] != trial["response"])
            ):
                raise ValueError("Submission mismatch")
        if trial["status"] != "submit" and trial["response"]:
            raise ValueError("Unexpected answer")
        seen = set()
        useful = {"text_search": set(), "similar_nodes": set()}
        tools = []
        for event in trial["turns"]:
            info = event["reply"]
            if not info["request_id"] or info["request_id"] in ids or info["model"] != MODEL:
                raise ValueError("Missing or reused completion, or unexpected model")
            ids.add(info["request_id"])
            calls = [item for item in info["content"] if item["type"] == "tool_use"]
            if event["results"] and (
                len(calls) != len(event["results"])
                or [t["name"] for t in calls] != [t["name"] for t in event["results"]]
            ):
                raise ValueError("Broken tool linkage")
            for call, res in zip(calls, event["results"]):
                records = res["payload"].get("rows", [])
                returned = show(records)[1]
                if res["name"] in useful and (returned - seen).intersection(keys[k]["path"]):
                    useful[res["name"]].add(json.dumps(call["input"], sort_keys=True))
                seen.update(returned)
                if records:
                    tools.append(res["name"])
        if seen != set(trial["seen"]):
            raise ValueError("Evidence mismatch")
        metrics = grader.score(k, trial["response"], seen)
        values = {
            k: trial[k]
            for k in (
                "input",
                "output",
                "calls",
                "queries",
                "status",
                "total_ms",
                "retrieval_ms",
                "text_queries",
                "node_queries",
            )
        }
        rows.append(
            {
                "id": k,
                "method": m,
                **{p: keys[k][p] for p in ("block", "hops", "forks")},
                **values,
                **metrics,
                "dense_hits": tools.count("text_search"),
                "structural_hits": tools.count("similar_nodes"),
                "tools": tools,
                "dense_useful": len(useful["text_search"]),
                "structural_useful": len(useful["similar_nodes"]),
            }
        )
    return rows


def blockers(rows):
    failures = []
    long = [r for r in rows if r["forks"] == 3 and r["hops"] == 20]
    if len({r["id"] for r in long if r["method"] == "vector" and r.get("dense_useful", 0) >= 2}) < 2:
        failures.append(
            "Two distinct text searches must contribute new evidence on two long branched cases."
        )
    if (
        len(
            {
                r["id"]
                for r in rows
                if r["method"] == "graph_embedding" and r.get("structural_useful", 0) > 0
            }
        )
        < 2
    ):
        failures.append("Structural search must contribute new evidence on two separate claims.")
    for m in ("sql", "graph"):
        if not any(r["strict"] and r["method"] == m for r in long):
            failures.append(f"No supported long branched claim for {m} in the pilot.")
    for m in METHODS:
        if not any(r["method"] == m and r["tools"] for r in rows):
            failures.append(f"No returned evidence for {m}.")
    return failures


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "action", nargs="?", choices=("prepare", "preflight", "pilot", "gate", "test", "report")
    )
    p.add_argument("--workers", type=int, default=4)
    p.add_argument(
        "--reviewed",
        action="store_true",
        help="Confirm independent review for paid development sessions",
    )
    args = p.parse_args()
    if not args.action:
        p.print_help()
        return
    if args.action == "prepare":
        import fresh

        embed = fresh.embed

        if not DEV.exists():
            fresh.build(DEV, 158467, "dev")
        embed(DEV)
    elif args.action == "preflight":
        from offline12 import audit

        audit(DEV)
    elif args.action == "pilot":
        if not args.reviewed:
            p.error("Independent scientific and technical review required before qualification")
        from offline12 import audit

        audit(DEV)
        run(DEV, chosen(DEV, True), args.workers)
    elif args.action == "gate":
        rows = score(DEV, chosen(DEV, True))
        print(len(rows), "dev sessions", blockers(rows))
        if blockers(rows):
            raise SystemExit(1)
    elif args.action == "test":
        if not args.reviewed:
            p.error("Require independent approval after pilot")
        if (DEV / "protocol.sha256").read_text() != fingerprint(DEV):
            raise RuntimeError("Development protocol changed")
        failures = blockers(score(DEV, chosen(DEV, True)))
        if failures:
            raise RuntimeError(failures)
        import fresh

        embed = fresh.embed
        from qualification import qualify

        lock = HERE / "runs" / "lock.json"
        if not lock.exists():
            write(lock, {"seed": secrets.randbits(96), "protocol": protocol_hash()})
        frozen = read(lock)
        if protocol_hash() != frozen["protocol"]:
            raise RuntimeError("Test already locked")
        if not TEST.exists():
            fresh.build(TEST, frozen["seed"], "test")
        if int((TEST / "seed.txt").read_text()) != frozen["seed"]:
            raise RuntimeError("Dataset modified")
        if not (TEST / "derived" / "encoding.json").exists():
            embed(TEST)
        qualify(TEST, "test")
        run(TEST, chosen(TEST), args.workers)
    elif args.action == "report":
        from stats12 import summarize

        summarize(score(TEST, chosen(TEST)), TEST / "summary")


if __name__ == "__main__":
    main()

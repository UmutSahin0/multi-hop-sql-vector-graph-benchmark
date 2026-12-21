"""Shared inference for byte-identical inputs with restartable local storage."""

import json
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from bench import HERE, LIMIT, MODEL, SYSTEM, TOOL, signature
from retrieve_erp import lines


def ask(client, out, name):
    text = (out / "prompts" / name).read_text(encoding="utf8")
    if signature(text) != name:
        raise ValueError("Prompt settings changed")
    start = time.perf_counter()
    resp = client.messages.create(
        model=MODEL,
        system=SYSTEM,
        thinking={"type": "disabled"},
        max_tokens=LIMIT,
        tools=[TOOL],
        tool_choice={"type": "tool", "name": "submit"},
        messages=[{"role": "user", "content": text}],
    )
    usage = resp.usage
    return {
        "prompt": name,
        "model": resp.model,
        "stop": resp.stop_reason,
        "ms": round((time.perf_counter() - start) * 1000, 4),
        "input": usage.input_tokens
        + (usage.cache_read_input_tokens or 0)
        + (usage.cache_creation_input_tokens or 0),
        "output": usage.output_tokens,
        "response": next((b.input for b in resp.content if b.type == "tool_use"), {}),
    }


def answer(out, workers, limit):
    from anthropic import Anthropic
    from dotenv import load_dotenv

    load_dotenv(HERE.parents[1] / ".env")
    if not os.getenv("ANTHROPIC_API_KEY"):
        raise ValueError("Set ANTHROPIC_API_KEY")
    dest = out / "answers.jsonl"
    names = list(dict.fromkeys(r["prompt"] for r in lines(out / "search.jsonl")))
    done = {r["prompt"] for r in lines(dest)} if dest.exists() else set()
    jobs = [n for n in names if n not in done][:limit]
    print(len(names), "unique,", len(done), "saved,", len(jobs), "new")
    if not jobs:
        return
    count = errors = 0
    with (
        Anthropic(timeout=90, max_retries=3) as client,
        dest.open("a", encoding="utf8") as f,
        ThreadPoolExecutor(workers) as pool,
    ):
        for i in range(0, len(jobs), workers * 4):
            pending = [pool.submit(ask, client, out, k) for k in jobs[i : i + workers * 4]]
            for future in as_completed(pending):
                try:
                    row = future.result()
                except Exception as exc:
                    errors += 1
                    print(type(exc).__name__, getattr(exc, "status_code", None))
                    if errors >= 4:
                        for task in pending:
                            task.cancel()
                        raise
                    continue
                f.write(json.dumps(row) + "\n")
                f.flush()
                count += 1
                if count % 25 == 0:
                    print(count, "/", len(jobs))
    if errors:
        raise RuntimeError("Rerun answer to finish remaining requests")

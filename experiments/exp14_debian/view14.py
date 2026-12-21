"""Render a portable, offline dashboard from aggregate CSVs without API keys."""

import csv
import json
from pathlib import Path


def load(root, name):
    with (root / (name + ".csv")).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def render(root):
    data = {k: load(root, k) for k in ("overall", "groups", "by_hop", "sessions")}
    if len(data["sessions"]) != 240 or len(data["by_hop"]) != 80:
        raise ValueError("Incomplete study")
    page = (root.parents[1] / "template14.html").read_text(encoding="utf8")
    (root / "dashboard.html").write_text(
        page.replace(
            "/*ROWS*/null", json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
        ),
        encoding="utf8",
    )


if __name__ == "__main__":
    render(Path(__file__).resolve().parent / "results" / "main")

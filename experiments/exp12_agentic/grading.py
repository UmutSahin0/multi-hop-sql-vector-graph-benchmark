"""Exp12 offline scoring. Neither the module nor the reference key belongs in a retrieval tool."""

import json
import re
import sqlite3
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader

_NUMERIC = ("kg", "cents_per_kg", "rate", "cap")
_ALLOWED = {"visit", "feeds", "category", "supplier", *_NUMERIC}
_CENT = Decimal("0.01")


def _credit(supplier, kg, cents_per_kg, rate, cap):
    gross = Decimal(kg) * cents_per_kg * rate / 10000
    amount = min(gross.quantize(_CENT, rounding=ROUND_HALF_UP), cap)
    return {"supplier": supplier, "usd": f"{amount:.2f}"}


def _one(items):
    (item,) = items
    return item


@dataclass(frozen=True)
class _Reference:
    visit: str
    feeds: str
    category: str
    required_ids: frozenset[str]
    inputs: tuple
    answer: dict


def _reconstruct(db, key):
    """Verify the labeled route from raw postings. Text labels are audited at data generation."""
    path = key["path"]
    ticket, visit, dispatch, *lots, receipt, po, vendor, agreement = path
    if not lots or len(path) != key["hops"] + 1 or len(set(path)) != len(path):
        raise ValueError("Invalid path length or repeated record")
    _one(
        db.execute(
            """SELECT t.ticket FROM tickets t JOIN field_visits f USING(ticket)
        JOIN deliveries d USING(dispatch)
        WHERE t.ticket=? AND f.visit=? AND d.dispatch=? AND d.lot=?""",
            (ticket, visit, dispatch, lots[0]),
        )
    )
    required = set(path)
    feeds = ""
    for lot, destination in zip(lots, [*lots[1:], receipt], strict=True):
        rows = list(
            db.execute(
                """SELECT i.feeder, i.source_lot, i.receipt FROM material_issues i
            JOIN work_orders w USING(lot) WHERE i.lot=?""",
                (lot,),
            )
        )
        if len(rows) != 1 and (len(rows) != 2 or {r[0] for r in rows} != {"A", "B"}):
            raise ValueError(f"Invalid postings for {lot}")
        target = (None, receipt) if destination == receipt else (destination, None)
        feeder = _one(f for f, src, rec in rows if (src, rec) == target)
        required.add(f"{lot}/{feeder}")
        if len(rows) == 2:
            feeds += feeder
    if len(feeds) != key["forks"] or key["semantic_steps"] != len(feeds) + 2:
        raise ValueError("Fork count conflicts with material postings")
    kg, cents, name, blob = _one(
        db.execute(
            """SELECT r.kg,p.cents_per_kg,s.name,a.pdf FROM receipts r
        JOIN purchase_orders p USING(po) JOIN suppliers s USING(vendor)
        JOIN agreements a ON s.agreement=a.ref
        WHERE r.receipt=? AND p.po=? AND s.vendor=? AND a.ref=?""",
            (receipt, po, vendor, agreement),
        )
    )
    category = key["category"]
    text = "\n".join(page.extract_text() for page in PdfReader(BytesIO(blob)).pages)
    if name not in text or agreement not in text:
        raise ValueError("Agreement identifiers do not match the supplier")
    rate, cap = _one(re.findall(re.escape(category) + r"\s+(\d+)%\s+(\d+\.\d{2})", text))
    inputs = (kg, cents, int(rate), Decimal(cap))
    answer = _credit(name, *inputs)
    if answer != key["answer"]:
        raise ValueError("Raw receipt, order, and agreement conflict with the reference amount")
    return _Reference(visit, feeds, category, frozenset(required), inputs, answer)


def _plain(text):
    return " ".join(text.casefold().split()) if isinstance(text, str) else None


def _prediction(response):
    supplier = response.get("supplier")
    if not _plain(supplier):
        return None, None
    values = tuple(response.get(k) for k in _NUMERIC)
    if any(type(v) not in (int, float) or not (0 < v < 10**9) for v in values):
        return None, None
    inputs = tuple(Decimal(str(v)) for v in values)
    if any(v != int(v) for v in inputs[:3]) or inputs[2] > 100 or inputs[3] != inputs[3].quantize(_CENT):
        return None, None
    return inputs, _credit(supplier, *inputs)


class Grader:
    """Resolve private references offline, then score submissions using trusted retrieval logs."""

    def __init__(self, folder: Path):
        folder = Path(folder)
        keys = json.loads((folder / "key.json").read_text(encoding="utf8"))
        self._references = {}
        db = sqlite3.connect((folder / "erp.sqlite").resolve().as_uri() + "?mode=ro", uri=True)
        try:
            for qid, key in keys.items():
                try:
                    self._references[qid] = _reconstruct(db, key)
                except (ValueError, KeyError) as exc:
                    raise ValueError(f"Invalid private reference for {qid}: {exc}") from exc
        finally:
            db.close()

    def score(self, qid: str, response: dict, seen: set[str]) -> dict:
        expected = self._references[qid]
        r = response if isinstance(response, dict) else {}
        covered = expected.required_ids <= set(seen)
        visit_ok = r.get("visit") == expected.visit
        feeds_ok = r.get("feeds") == expected.feeds
        submitted, prediction = _prediction(r)
        category_ok = r.get("category") == expected.category
        correct = prediction is not None and (
            _plain(prediction["supplier"]) == _plain(expected.answer["supplier"])
            and prediction["usd"] == expected.answer["usd"]
        )
        checks = {
            "wrong_schema": set(r) == _ALLOWED,
            "missing_evidence": covered,
            "wrong_visit": visit_ok,
            "wrong_feeds": feeds_ok,
            "wrong_category": category_ok,
            "wrong_inputs": submitted == expected.inputs,
            "wrong_answer": correct,
        }
        return {
            "correct": correct,
            "covered": covered,
            "traced": visit_ok and feeds_ok,
            "inputs_ok": category_ok and submitted == expected.inputs,
            "strict": all(checks.values()),
            "reason": ",".join(reason for reason, ok in checks.items() if not ok) or "ok",
            "prediction": prediction,
        }

"""Adversarial scoring fixtures. No evaluation files, model access or network are used."""

import json
import sqlite3
import tempfile
import unittest
from decimal import Decimal
from io import BytesIO
from pathlib import Path

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from grading import Grader, _credit


def _agreement():
    # A real single-page PDF with a distractor category and a binding cap.
    pdf = PdfWriter()
    page = pdf.add_blank_page(width=595, height=842)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F"): font})}
    )
    content = DecodedStreamObject()
    content.set_data(
        b"BT /F 10 Tf 40 740 Td (AG-1 Wire Ltd) Tj "
        b"0 -20 Td (Voltage loss 7% 950.00) Tj "
        b"0 -20 Td (Sheath splitting 15% 100.00) Tj ET"
    )
    page[NameObject("/Contents")] = content
    buf = BytesIO()
    pdf.write(buf)
    return buf.getvalue()


class StrictGradingTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        db = sqlite3.connect(self.folder / "erp.sqlite")
        try:
            schema = Path(__file__).resolve().parents[1] / "exp11_erp" / "schema.sql"
            db.executescript(schema.read_text(encoding="utf8"))
            db.execute("INSERT INTO agreements(ref,pdf) VALUES ('AG-1',?)", (_agreement(),))
            db.executescript("""
            INSERT INTO suppliers(vendor,name,agreement) VALUES ('VN-1','Wire Ltd','AG-1');
            INSERT INTO purchase_orders(po,vendor,cents_per_kg) VALUES ('PO-1','VN-1',1000);
            INSERT INTO receipts(receipt,po,kg) VALUES ('GR-1','PO-1',200),('GR-2','PO-1',400);
            INSERT INTO work_orders(lot) VALUES ('WO-1'),('WO-2'),('WO-3');
            INSERT INTO material_issues VALUES
              ('WO-1','A',100,NULL,'GR-2'), ('WO-1','B',100,'WO-2',NULL),
              ('WO-2','A',100,'WO-3',NULL),
              ('WO-3','A',100,NULL,'GR-1'), ('WO-3','B',100,NULL,'GR-2');
            INSERT INTO deliveries(dispatch,lot) VALUES ('DN-1','WO-1');
            INSERT INTO tickets(ticket) VALUES ('CS-1');
            INSERT INTO field_visits(visit,ticket,dispatch) VALUES ('FV-1','CS-1','DN-1');
            """)
        finally:
            db.close()
        self.path = ["CS-1", "FV-1", "DN-1", "WO-1", "WO-2", "WO-3", "GR-1", "PO-1", "VN-1", "AG-1"]
        self.seen = set(self.path) | {"WO-1/B", "WO-2/A", "WO-3/A"}
        self.key = {
            "path": self.path,
            "hops": 9,
            "forks": 2,
            "semantic_steps": 4,
            "answer": {"supplier": "Wire Ltd", "usd": "100.00"},
            "category": "Sheath splitting",
        }
        self.write_key()
        self.grader = Grader(self.folder)
        self.submission = {
            "supplier": "Wire Ltd",
            "visit": "FV-1",
            "feeds": "BA",
            "kg": 200,
            "cents_per_kg": 1000,
            "rate": 15,
            "cap": 100.0,
            "category": "Sheath splitting",
        }

    def write_key(self):
        (self.folder / "key.json").write_text(json.dumps({"Q": self.key}), encoding="utf8")

    def score(self, **patch):
        return self.grader.score("Q", {**self.submission, **patch}, self.seen)

    def test_exact_result_and_rounding(self):
        self.assertTrue(self.score()["strict"])
        self.assertEqual(_credit("A", 1, 101, 50, Decimal("5.00"))["usd"], "0.51")

    def test_accidental_match_on_capped_credit(self):
        for error in ({"kg": 400}, {"cents_per_kg": 1500}, {"rate": 9}, {"category": "Voltage loss"}):
            with self.subTest(error=error):
                result = self.score(**error)
                self.assertTrue(result["correct"])
                self.assertFalse(result["inputs_ok"])
                self.assertFalse(result["strict"])

    def test_wrong_visit_and_bad_routes(self):
        for error in (
            {"feeds": "AB"},
            {"feeds": "B"},
            {"feeds": "BAA"},
            {"feeds": "B A"},
            {"visit": "FV-2"},
        ):
            with self.subTest(error=error):
                result = self.score(**error)
                self.assertFalse(result["traced"])
                self.assertFalse(result["strict"])
        for item in self.seen:
            with self.subTest(omitted=item):
                result = self.grader.score("Q", self.submission, self.seen - {item})
                self.assertFalse(result["covered"])
                self.assertFalse(result["strict"])

    def test_invalid_tool_payloads(self):
        for bad in (True, "200", 0, -1, None, 1.5, [], {}, float("inf"), float("nan")):
            self.assertFalse(self.score(kg=bad)["strict"])
        for field in self.submission:
            missing = {k: v for k, v in self.submission.items() if k != field}
            self.assertFalse(self.grader.score("Q", missing, self.seen)["strict"])
        self.assertFalse(self.score(answer="100")["strict"])
        self.assertFalse(self.grader.score("Q", None, self.seen)["strict"])

    def test_rejects_corrupt_reference(self):
        self.key["answer"]["usd"] = "101.00"
        self.write_key()
        with self.assertRaisesRegex(ValueError, "Invalid private reference"):
            Grader(self.folder)

    def test_no_forks_require_explicit_empty_string(self):
        db = sqlite3.connect(self.folder / "erp.sqlite")
        try:
            db.execute("DELETE FROM material_issues WHERE receipt='GR-2'")
            db.commit()
        finally:
            db.close()
        self.key.update(forks=0, semantic_steps=2)
        self.write_key()
        self.grader = Grader(self.folder)
        self.assertTrue(self.score(feeds="")["strict"])
        self.assertFalse(self.score(feeds="BA")["strict"])

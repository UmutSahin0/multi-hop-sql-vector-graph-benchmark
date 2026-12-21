from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
METHODS = ("sql", "vector", "graph", "graph_embedding")
MODES = ("topic", "number")


def dates(db):
    result = {}
    for doc, raw in db.execute("SELECT id,xml FROM publications"):
        node = ET.fromstring(raw).find("{*}date")
        result[doc] = " ".join(node.findtext("{*}" + field) or "" for field in ("month", "year")).strip()
    return result

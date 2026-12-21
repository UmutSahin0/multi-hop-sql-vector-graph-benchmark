"""A raw SQLite archive. The only links are the publisher's own XML fields."""

import hashlib
import json
import sqlite3
from pathlib import Path
from xml.etree import ElementTree as ET

import networkx as nx
import requests

HERE = Path(__file__).resolve().parent
CACHE = HERE / ".cache"
MANIFEST = HERE / "manifest.json"
INDEX = "https://www.rfc-editor.org/rfc-index.xml"
PDF = "https://www.rfc-editor.org/rfc/rfc{}.pdf"
FIELDS = ("updates", "obsoletes", "updated-by", "obsoleted-by")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fetch(url, name, expected=None):
    CACHE.mkdir(exist_ok=True)
    path = CACHE / name
    if not path.exists():
        response = requests.get(url, timeout=90)
        response.raise_for_status()
        if expected and digest(response.content) != expected:
            raise ValueError(f"Unexpected file at {url}")
        path.write_bytes(response.content)
    data = path.read_bytes()
    if expected and digest(data) != expected:
        raise ValueError(f"Check {name} against the benchmark manifest")
    return data


def norm(text):
    return " ".join(text.split())


def parse(raw):
    entry = ET.fromstring(raw)
    for node in entry.iter():
        node.tag = node.tag.split("}")[-1]
    doc = entry.findtext("doc-id")
    title = norm(entry.findtext("title"))
    abstract = norm(" ".join(p.text or "" for p in entry.findall("abstract/p")))
    links = {k: [n.text for n in entry.findall(k + "/doc-id")] for k in FIELDS}
    return doc, title, abstract, links


def store(index, ids=None, pdfs=None):
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE publications(id TEXT PRIMARY KEY, xml BLOB NOT NULL)")
    db.execute("CREATE TABLE files(id TEXT PRIMARY KEY, pdf BLOB NOT NULL)")
    for entry in ET.fromstring(index).findall("{*}rfc-entry"):
        key = entry.findtext("{*}doc-id")
        if ids is None or key in ids:
            db.execute("INSERT INTO publications VALUES (?,?)", (key, ET.tostring(entry)))
    db.executemany("INSERT INTO files VALUES (?,?)", (pdfs or {}).items())
    db.commit()
    db.execute("PRAGMA query_only=ON")
    return db


def source(db):
    return {
        doc: (title, abstract, links)
        for (raw,) in db.execute("SELECT xml FROM publications ORDER BY id")
        for doc, title, abstract, links in [parse(raw)]
    }


def build_graph(records):
    graph = nx.Graph()
    graph.add_nodes_from(records)
    for doc, (_, _, links) in records.items():
        for kind in FIELDS[:2]:
            for dst in links[kind]:
                if dst in records:
                    graph.add_edge(doc, dst, kind=kind, newer=doc)
    return graph


def load():
    manifest = json.loads(MANIFEST.read_text(encoding="utf8"))
    pdfs = {k: fetch(PDF.format(k[3:]), k + ".pdf", sha) for k, sha in manifest["pdfs"].items()}
    db = store(fetch(INDEX, "rfc-index.xml"), set(manifest["ids"]), pdfs)
    records = source(db)
    if fingerprint(records) != manifest["fingerprint"]:
        raise ValueError("The RFC catalogue changed. Use the original rfc-index.xml in .cache")
    return db, records


def fingerprint(records):
    # New RFCs can cite existing ones. Ignore later reverse links outside the frozen corpus.
    rows = [
        (k, t, a, [[d for d in links[f] if d in records] for f in FIELDS])
        for k, (t, a, links) in sorted(records.items())
    ]
    return digest(json.dumps(rows).encode())


def snippets(db, records):
    from io import BytesIO

    from pypdf import PdfReader

    for doc, (title, abstract, _) in records.items():
        yield doc, 0, title + ". " + abstract
    for doc, blob in db.execute("SELECT id,pdf FROM files ORDER BY id"):
        for n, page in enumerate(PdfReader(BytesIO(blob)).pages, 1):
            words = norm(page.extract_text() or "").split()
            for i in range(0, len(words), 130):
                chunk = " ".join(words[i : i + 155])
                if len(chunk) > 70:
                    yield doc, n, chunk
                if i + 155 >= len(words):
                    break

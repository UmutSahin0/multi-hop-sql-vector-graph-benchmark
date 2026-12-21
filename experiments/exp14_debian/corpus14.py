"""Build a local raw catalog and its two derived indexes. No answer edges in SQL."""

import json
import lzma
import re
import sqlite3
from contextlib import closing
from pathlib import Path

import numpy as np
from scipy import sparse

from download14 import CACHE, FILES, LOCK

ROOT = Path(__file__).resolve().parent
DB = CACHE / "catalog.sqlite"
SCHEMA = """
CREATE TABLE packages(
 package TEXT, version TEXT, arch TEXT, section TEXT, source TEXT, summary TEXT, description_md5 TEXT,
 depends TEXT, pre_depends TEXT, raw TEXT NOT NULL, PRIMARY KEY(package,version,arch));
CREATE TABLE translations(package TEXT, description_md5 TEXT, description_en TEXT, raw TEXT NOT NULL,
 PRIMARY KEY(package,description_md5));
"""
TOKEN = re.compile(r"^([a-z0-9][a-z0-9+.-]*)(?::[a-z0-9-]+)?(?:\s*\([^)]*\))?$")


def paragraphs(path):
    with lzma.open(path, "rt", encoding="utf-8") as stream:
        lines = []
        for line in stream:
            if line.strip():
                lines.append(line)
            elif lines:
                yield "".join(lines)
                lines = []
        if lines:
            yield "".join(lines)


def parse(raw):
    fields = {}
    key = None
    for line in raw.split("\n"):
        if not line:
            continue
        if line.startswith((" ", "\t")):
            if key is None:
                raise ValueError("Orphan continuation")
            fields[key] += "\n" + line
        else:
            key, value = line.split(":", 1)
            fields[key] = value.lstrip()
    return fields


def records(file, fields):
    for raw in paragraphs(CACHE / Path(file).name):
        f = parse(raw)
        yield tuple(f.get(k, "") for k in fields) + (raw,)


def build_sql():
    import hashlib

    expected = json.loads(LOCK.read_text(encoding="utf-8"))
    for name in FILES:
        if (
            hashlib.sha256((CACHE / Path(name).name).read_bytes()).hexdigest()
            != expected[name]
        ):
            raise ValueError(name)
    if DB.exists():
        raise FileExistsError(DB)
    tmp = DB.with_suffix(".building")
    with closing(sqlite3.connect(tmp)) as db, db:
        db.executescript(
            "DROP TABLE IF EXISTS packages; DROP TABLE IF EXISTS translations;" + SCHEMA
        )
        db.executemany(
            "INSERT INTO packages VALUES (?,?,?,?,?,?,?,?,?,?)",
            records(
                FILES[0],
                (
                    "Package",
                    "Version",
                    "Architecture",
                    "Section",
                    "Source",
                    "Description",
                    "Description-md5",
                    "Depends",
                    "Pre-Depends",
                ),
            ),
        )
        db.executemany(
            "INSERT INTO translations VALUES (?,?,?,?)",
            records(FILES[1], ("Package", "Description-md5", "Description-en")),
        )
        print(
            "raw",
            db.execute(
                "SELECT count(*),count(distinct package) FROM packages"
            ).fetchone(),
            db.execute("SELECT count(*) FROM translations").fetchone(),
            flush=True,
        )
    tmp.replace(DB)


def connect():
    return sqlite3.connect(DB.as_uri() + "?mode=ro", uri=True)


def catalog(db):
    """One vertex per exact name. Keep all available version records as evidence."""
    return list(
        db.execute("""
    SELECT p.package,p.version,p.arch,p.section,p.source,p.summary,p.depends,p.pre_depends,
           COALESCE(NULLIF(t.description_en,''),p.summary)
    FROM packages p LEFT JOIN translations t USING(package,description_md5)
    ORDER BY p.package,p.version,p.arch""")
    )


def targets(value):
    for term in re.split(r"[,|]", value):
        if term.strip():
            match = TOKEN.fullmatch(term.strip())
            if not match:
                raise ValueError(f"Unparsed dependency {term!r}")
            yield match.group(1)


SCOPES = {
    "core": ("Depends", "Pre-Depends"),
    "recommended": ("Depends", "Pre-Depends", "Recommends"),
    "declared": ("Depends", "Pre-Depends", "Recommends", "Suggests"),
}


def graph(rows, extra=None):
    names = sorted({row[0] for row in rows})
    index = {name: i for i, name in enumerate(names)}
    edges = set()
    unresolved = 0
    for name, ver, arch, _, _, _, dep, pre, description in rows:
        for clause in (dep, pre, *(extra or {}).get((name, ver, arch), ())):
            for dst in targets(clause):
                if dst in index:
                    edges.add((index[name], index[dst]))
                else:
                    unresolved += 1
    sources, destinations = zip(*sorted(edges), strict=True) if edges else ([], [])
    adj = sparse.csr_matrix(
        (np.ones(len(edges), dtype=np.float32), (sources, destinations)),
        shape=(len(names), len(names)),
    )
    return names, adj, unresolved


def role_vectors(adj):
    """Directed multiscale degree histograms with separate forward and reverse walks."""
    from sklearn.preprocessing import normalize

    forward = normalize(adj, norm="l1")
    reverse = normalize(adj.T.tocsr(), norm="l1")
    basis = np.eye(17, dtype=np.float32)
    x = np.hstack(
        [
            basis[np.floor(np.log2(1 + np.diff(m.indptr))).astype(int)]
            for m in (forward, reverse)
        ]
    )
    parts = [x]
    for walk in (forward, reverse):
        state = x
        for _ in range(5):
            state = walk @ state
            parts.append(state)
    return normalize(np.hstack(parts))


def build_graph():
    with closing(connect()) as db:
        rows = catalog(db)
        details = {
            (n, v, a): parse(raw)
            for n, v, a, raw in db.execute(
                "select package,version,arch,raw from packages"
            )
        }
    for mode, fields in SCOPES.items():
        extra = {
            k: [f.get(name, "") for name in fields[2:]] for k, f in details.items()
        }
        names, adj, unresolved = graph(rows, extra)
        sparse.save_npz(CACHE / f"{mode}.npz", adj)
        np.save(CACHE / f"{mode}-role.npy", role_vectors(adj))
        print(mode, len(names), adj.nnz, unresolved, flush=True)
    (CACHE / "names.json").write_text(json.dumps(names), encoding="utf-8")


if __name__ == "__main__":
    if not DB.exists():
        build_sql()
    build_graph()

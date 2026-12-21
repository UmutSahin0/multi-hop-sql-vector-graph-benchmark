"""Read-only ERP tools. Only model-selected calls move the search forward."""

import io
import json
import re
import sqlite3
import threading
import time
from collections import defaultdict
from contextlib import closing
from copy import deepcopy
from pathlib import Path

import numpy as np

MAX_ROWS = 24
TABLES = (
    "customers",
    "agreements",
    "suppliers",
    "supplier_audits",
    "purchase_orders",
    "receipts",
    "work_orders",
    "material_issues",
    "sales_orders",
    "deliveries",
    "invoices",
    "tickets",
    "field_visits",
    "correspondence",
)
TEXT = {
    "tickets": "complaint",
    "field_visits": "report",
    "receipts": "inspection",
    "work_orders": "shift_log",
    "correspondence": "body",
    "agreements": "pdf",
    "supplier_audits": "pdf",
}
E5 = "intfloat/multilingual-e5-small"
REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
IDS = {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": MAX_ROWS}
LIMIT = {"type": "integer", "minimum": 1, "maximum": MAX_ROWS}
TABLE = {"type": "string", "enum": list(TABLES)}
FILTER = {
    "type": "object",
    "description": 'Exact field matches. AND across fields, list values mean IN. Example {"id":["X","Y"]}.',
}


def schema(name, description, required, **properties):
    return {
        "name": name,
        "description": description,
        "input_schema": {
            "type": "object",
            "properties": properties,
            "required": required,
            "additionalProperties": False,
        },
    }


SQL = schema(
    "sql_select",
    "Run one read-only SQLite SELECT or WITH. Joins allowed. Without table, project primary IDs only. "
    "Every distinct matching ID is expanded to a raw record. With table, first column must be its ID "
    "(for material_issues select lot,feeder). Not for computed values or aggregates. PDFs returned as text.",
    ["sql"],
    sql={"type": "string", "maxLength": 4096},
    table=TABLE,
    limit=LIMIT,
)
METADATA = schema(
    "metadata",
    "Retrieve full records by ID or exact metadata. Filters accept multiple values per field. "
    "Omit table only for direct id lookup. No automatic joins.",
    ["filters"],
    filters=FILTER,
    table=TABLE,
    limit=LIMIT,
)
TEXT_SEARCH = schema(
    "text_search",
    "Rank matching text documents by E5 cosine similarity to a natural-language query. "
    "Filters apply before ranking. Returns up to 6 records by default.",
    ["query"],
    query={"type": "string", "maxLength": 1200},
    table={"type": "string", "enum": list(TEXT)},
    filters=FILTER,
    limit=LIMIT,
)
NODES = schema("nodes", "Read graph nodes by exact IDs, including outgoing links.", ["ids"], ids=IDS)
NEIGHBORS = schema(
    "neighbors",
    "Breadth-first traversal including seed nodes by default. Direction out by default. "
    "Optional kinds restrict every traversed edge. Depth defaults to 1. Query again from any returned ID.",
    ["ids"],
    ids=IDS,
    depth={"type": "integer", "minimum": 1, "maximum": 8},
    direction={"type": "string", "enum": ["in", "out", "both"]},
    kinds=IDS,
    include_seeds={"type": "boolean"},
    limit=LIMIT,
)
SIMILAR = schema(
    "similar_nodes",
    "Rank graph nodes by cosine similarity to the centroid of seed node embeddings. "
    "Excludes seeds. Structural similarity does not establish a recorded relationship. Default 6.",
    ["ids"],
    ids=IDS,
    table={"type": "string", "enum": [t for t in TABLES if t != "material_issues"]},
    limit=LIMIT,
)
TOOLS = {
    "sql": [SQL],
    "vector": [METADATA, TEXT_SEARCH],
    "graph": [NODES, NEIGHBORS],
    "graph_embedding": [NODES, NEIGHBORS, SIMILAR],
}


def json_rows(path):
    with path.open(encoding="utf8") as f:
        yield from map(json.loads, f)


def authorize(action, arg1, arg2, db_name, _source):
    if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_RECURSIVE):
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ and db_name == "main" and arg1 in TABLES:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_FUNCTION and arg2 in {
        "lower",
        "upper",
        "substr",
        "length",
        "coalesce",
        "ifnull",
        "trim",
        "count",
        "max",
        "min",
        "sum",
        "avg",
        "abs",
        "round",
        "like",
        "glob",
        "instr",
        "replace",
        "date",
        "group_concat",
    }:
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def validate(tool, args):
    spec = tool["input_schema"]
    if (
        not isinstance(args, dict)
        or set(args) - spec["properties"].keys()
        or set(spec["required"]) - args.keys()
    ):
        raise ValueError("Invalid argument names or missing required arguments")
    for k, v in args.items():
        s = spec["properties"][k]
        t = s["type"]
        if t == "array":
            ok = (
                isinstance(v, list)
                and 1 <= len(v) <= MAX_ROWS
                and all(isinstance(i, str) and 1 <= len(i) <= 100 for i in v)
            )
        elif t == "string":
            ok = (
                isinstance(v, str)
                and v.strip()
                and len(v) <= s.get("maxLength", 100)
                and ("enum" not in s or v in s["enum"])
            )
        elif t == "integer":
            ok = type(v) is int and s["minimum"] <= v <= s["maximum"]
        elif t == "object":
            ok = isinstance(v, dict) and len(v) <= 16
        else:
            ok = type(v) is bool
        if not ok:
            raise ValueError(f"Invalid {k}")


class Stores:
    """Share immutable data across model sessions. SQL and traversal state are call-local."""

    def __init__(self, folder: Path):
        from pypdf import PdfReader

        folder = Path(folder)
        self._uri = (folder / "erp.sqlite").resolve().as_uri() + "?mode=ro"
        self._encoder = None
        self._lock = threading.Lock()
        self._raw = {}
        self._tables = defaultdict(list)
        self._columns = {}
        self._issues = defaultdict(list)
        with closing(sqlite3.connect(self._uri, uri=True)) as db:
            db.row_factory = sqlite3.Row
            for table in TABLES:
                cursor = db.execute(f"SELECT * FROM {table}")
                self._columns[table] = [col[0] for col in cursor.description]
                for row in cursor:
                    record = dict(row)
                    if "pdf" in record:
                        pages = PdfReader(io.BytesIO(record["pdf"])).pages
                        record["pdf"] = "\n".join(p.extract_text() for p in pages)
                    key = row[0]
                    if table == "material_issues":
                        self._issues[key].append({k: v for k, v in record.items() if k != "lot"})
                        key = f"{key}/{row['feeder']}"
                    if key in self._raw:
                        raise ValueError("Duplicate ERP record ID")
                    self._raw[key] = {"id": key, "table": table, **record}
                    self._tables[table].append(key)
        for lot, items in self._issues.items():
            self._raw[lot]["issues"] = sorted(items, key=lambda item: item["feeder"])
        derived = folder / "derived"
        self._nodes = {d["id"]: d for d in json_rows(derived / "nodes.jsonl")}
        self._out = defaultdict(list)
        self._inc = defaultdict(list)
        for edge in json_rows(derived / "edges.jsonl"):
            a = edge.pop("from")
            b = edge["to"]
            self._out[a].append(edge)
            self._inc[b].append((edge["kind"], a))
            if edge["kind"] == "material":
                self._nodes[a].setdefault("issues", []).append(
                    {
                        "feeder": edge["feeder"],
                        "kg": edge["kg"],
                        "source_lot": b if self._nodes[b]["table"] == "work_orders" else None,
                        "receipt": b if self._nodes[b]["table"] == "receipts" else None,
                    }
                )
        self._doc_ids = []
        for doc in json_rows(derived / "documents.jsonl"):
            key = doc["id"]
            self._doc_ids.append(key)
            field = TEXT[doc["table"]]
            if self._raw[key][field] != doc["text"]:
                raise ValueError("Text index does not match raw SQL")
            self._nodes[key][field] = doc["text"]
        for k, node in self._nodes.items():
            if "issues" in node:
                node["issues"].sort(key=lambda item: item["feeder"])
            if self._raw[k] != node:
                raise ValueError(f"Graph record differs from source: {k}")
        self._node_ids = list(self._nodes)
        self._node_indices = {v: i for i, v in enumerate(self._node_ids)}
        self._text = np.load(derived / "text.npy", allow_pickle=False)
        self._structure = np.load(derived / "nodes.npy", allow_pickle=False)
        config = json.loads((derived / "encoding.json").read_text(encoding="utf8"))
        if (
            (config["model"], config["revision"]) != (E5, REVISION)
            or self._text.shape != (len(self._doc_ids), 384)
            or self._structure.shape != (len(self._nodes), 256)
        ):
            raise ValueError("Incompatible index dimensions or model")

    def tools(self, method):
        if method not in TOOLS:
            raise ValueError("Unknown method")
        return deepcopy(TOOLS[method])

    def help(self, method):
        self.tools(method)
        general = (
            f"Each call can return up to {MAX_ROWS} records with id and table. "
            "Batch related IDs, narrow broad searches or revisit records as needed. "
            "Work orders include their material_issues rows under issues. PDFs are extracted into pdf. "
            "Tables (primary ID first, lot + feeder for material_issues): "
            + "; ".join(f"{k}({','.join(v)})" for k, v in self._columns.items())
            + ". "
        )
        if method.startswith("graph"):
            return (
                general + "Graph nodes use source IDs. Material postings appear as edges. "
                "Outgoing links in out have kind and to. Kinds: "
                + ", ".join(sorted({edge["kind"] for es in self._out.values() for edge in es}))
                + "."
            )
        if method == "sql":
            return (
                general
                + "Use actual column names in SQL. Returned id, table and issues are output annotations."
            )
        return (
            general
            + "Use metadata for exact values and text_search for meaning. Filters match non-text fields."
        )

    def call(self, method, name, args):
        tool = next((t for t in TOOLS.get(method, []) if t["name"] == name), None)
        if tool is None:
            raise ValueError("Unavailable tool")
        validate(tool, args)
        action = self._nodes_by_id if name == "nodes" else getattr(self, "_" + name)
        return deepcopy(action(**args))

    def _sql_select(self, sql, table=None, limit=MAX_ROWS):
        if not re.match(r"^\s*(SELECT|WITH)\b", sql, re.IGNORECASE):
            raise ValueError("Expected a SELECT or WITH statement")
        result = {}
        try:
            with closing(sqlite3.connect(self._uri, uri=True, timeout=0.5)) as db:
                db.execute("PRAGMA query_only=ON")
                db.execute("PRAGMA trusted_schema=OFF")
                for label, bound in [
                    (sqlite3.SQLITE_LIMIT_SQL_LENGTH, 4096),
                    (sqlite3.SQLITE_LIMIT_LENGTH, 65536),
                    (sqlite3.SQLITE_LIMIT_COLUMN, 64),
                    (sqlite3.SQLITE_LIMIT_EXPR_DEPTH, 48),
                    (sqlite3.SQLITE_LIMIT_COMPOUND_SELECT, 8),
                    (sqlite3.SQLITE_LIMIT_VDBE_OP, 30000),
                    (sqlite3.SQLITE_LIMIT_VARIABLE_NUMBER, 0),
                    (sqlite3.SQLITE_LIMIT_ATTACHED, 0),
                ]:
                    db.setlimit(label, bound)
                ticks = 0
                deadline = time.monotonic() + 0.75

                def interrupt():
                    nonlocal ticks
                    ticks += 1
                    return ticks > 6000 or time.monotonic() > deadline

                db.set_progress_handler(interrupt, 1000)
                db.set_authorizer(authorize)
                for row in db.execute(sql):
                    if table == "material_issues":
                        if len(row) < 2:
                            raise ValueError("Select lot and feeder")
                        keys = (f"{row[0]}/{row[1]}",)
                    else:
                        keys = row[:1] if table else row
                    for key in keys:
                        record = self._raw.get(key)
                        if record is not None and (not table or table == record["table"]):
                            result[key] = record
                            if len(result) >= limit:
                                return list(result.values())
                    if time.monotonic() > deadline:
                        raise ValueError("Query exceeded time limit")
        except (sqlite3.Error, MemoryError) as exc:
            raise ValueError(f"SQL rejected: {exc}") from exc
        return list(result.values())

    def _filters(self, table, filters):
        allowed = {"id"} | (set(self._columns[table]) if table else set())
        terms = {}
        for k, v in filters.items():
            values = v if isinstance(v, list) else [v]
            if (
                k not in allowed
                or k == TEXT.get(table)
                or not 1 <= len(values) <= MAX_ROWS
                or not all(isinstance(i, (str, int, float)) or i is None for i in values)
            ):
                raise ValueError("Filter by metadata fields, using table for non-ID fields")
            terms[k] = set(values)
        return terms

    def _metadata(self, filters, table=None, limit=MAX_ROWS):
        if not filters:
            raise ValueError("Specify at least one filter")
        terms = self._filters(table, filters)
        source = sorted(terms["id"], key=str) if "id" in terms else self._tables[table]
        result = []
        for k in source:
            row = self._raw.get(k)
            if (
                row
                and (not table or row["table"] == table)
                and all(row[field] in values for field, values in terms.items())
            ):
                result.append(row)
                if len(result) >= limit:
                    break
        return result

    def _encode(self, query):
        with self._lock:
            if self._encoder is None:
                from sentence_transformers import SentenceTransformer

                self._encoder = SentenceTransformer(E5, revision=REVISION, local_files_only=True)
            return self._encoder.encode(
                "query: " + query, normalize_embeddings=True, show_progress_bar=False
            )

    def warmup(self):
        self._encode("equipment service")

    def _text_search(self, query, table=None, filters=None, limit=6):
        terms = self._filters(table, filters or {})
        scores = self._text @ self._encode(query)
        rows = []
        for i in np.argsort(-scores, kind="stable"):
            row = self._raw[self._doc_ids[i]]
            if table and row["table"] != table:
                continue
            if all(row[k] in values for k, values in terms.items()):
                rows.append({**row, "score": float(scores[i])})
                if len(rows) >= limit:
                    break
        return rows

    def _node(self, key):
        return {**self._nodes[key], "out": self._out.get(key, [])}

    def _seeds(self, ids):
        return list(dict.fromkeys(k for k in ids if k in self._nodes))

    def _nodes_by_id(self, ids):
        return [self._node(k) for k in self._seeds(ids)]

    def _neighbors(self, ids, depth=1, direction="out", kinds=None, include_seeds=True, limit=MAX_ROWS):
        frontier = self._seeds(ids)
        seen = set(frontier)
        result = frontier[:limit] if include_seeds else []
        for _ in range(depth):
            if not frontier or len(result) >= limit:
                break
            layer = []
            for parent in frontier:
                adjacent = []
                if direction != "in":
                    adjacent.extend((e["kind"], e["to"]) for e in self._out.get(parent, []))
                if direction != "out":
                    adjacent.extend(self._inc.get(parent, []))
                for kind, dest in sorted(adjacent):
                    if dest not in seen and (not kinds or kind in kinds):
                        seen.add(dest)
                        layer.append(dest)
            result.extend(layer[: limit - len(result)])
            frontier = layer
        return self._nodes_by_id(result)

    def _similar_nodes(self, ids, table=None, limit=6):
        seeds = self._seeds(ids)
        if not seeds:
            return []
        centroid = self._structure[[self._node_indices[k] for k in seeds]].mean(axis=0)
        scores = self._structure @ (centroid / max(float(np.linalg.norm(centroid)), 1e-12))
        rows = []
        for i in np.argsort(-scores, kind="stable"):
            k = self._node_ids[i]
            if k in seeds or (table and self._nodes[k]["table"] != table):
                continue
            rows.append({**self._node(k), "score": float(scores[i])})
            if len(rows) >= limit:
                break
        return rows

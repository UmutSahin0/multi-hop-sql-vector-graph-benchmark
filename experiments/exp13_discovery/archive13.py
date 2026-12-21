"""Build synthetic development archives. Evaluator keys never enter the SQL store."""

import random
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from language13 import ACTIONS, SIGNALS, SYMPTOMS

RADII = (4, 8, 12, 16, 20)
# Site-specific response policy, not a causal model of the failures.
# For each symptom, the telemetry check and the documented first response.
POLICY = (
    (0, 4),
    (5, 2),
    (7, 9),
    (2, 8),
    (10, 1),
    (6, 11),
    (4, 5),
    (1, 0),
    (8, 3),
    (11, 10),
    (9, 6),
    (3, 7),
)
SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE bulletins(id TEXT PRIMARY KEY, symptom TEXT NOT NULL, check_for TEXT NOT NULL);
CREATE TABLE playbooks(id TEXT PRIMARY KEY, alarm TEXT NOT NULL, first_response TEXT NOT NULL);
CREATE TABLE spans(id TEXT PRIMARY KEY, parent TEXT REFERENCES spans(id) DEFERRABLE INITIALLY DEFERRED);
CREATE TABLE incidents(id TEXT PRIMARY KEY, trace_root TEXT UNIQUE REFERENCES spans(id), mitigation TEXT NOT NULL);
"""


@dataclass(frozen=True)
class Case:
    root: str
    report: str
    radius: int
    bulletin: str
    playbook: str
    incident: str

    @property
    def question(self):
        return (
            f'"{self.report}." Live trace {self.root}. Which archived incident has the same '
            "rooted call tree (ignoring sibling order and identifiers) and used the first response "
            "our site recommends for this complaint? Cite the applicable bulletin and playbook."
        )


def build(path: Path, seed=13091):
    """Generate one archive. Change seed to relabel and reorder, never for new independent data."""
    rng = random.Random(seed)
    used = set()

    def key():
        while True:
            value = f"{rng.getrandbits(48):012x}"
            if value not in used:
                used.add(value)
                return value

    rows = {name: [] for name in ("bulletins", "playbooks", "spans", "incidents")}

    def trace(depth, split):
        def span(parent=None):
            value = key()
            rows["spans"].append((value, parent))
            return value

        root = head = side = span()
        for _ in range(depth - 3):
            head = span(head)
        # Keep total size fixed as distinguishing depth changes.
        for _ in range(21 - depth):
            side = span(side)
        a, b = span(head), span(head)
        x, y, z = span(a), span(a), span(b)
        span(x)
        span(z if split else y)
        return root

    cases = []
    for index, (signal, response) in enumerate(POLICY):
        bulletin, playbook = key(), key()
        report, symptom = SYMPTOMS[index]
        check, alarm = SIGNALS[signal]
        action, mitigation = ACTIONS[response]
        rows["bulletins"].append((bulletin, symptom, check))
        rows["playbooks"].append((playbook, alarm, action))
        for radius in RADII:
            for split in (False, True):
                ref = key()
                rows["incidents"].append((ref, trace(radius, split), mitigation))
                cases.append(
                    Case(trace(radius, split), report, radius, bulletin, playbook, ref)
                )

    if path.exists():
        raise FileExistsError(path)
    db = sqlite3.connect(path)
    try:
        with db:
            db.executescript(SCHEMA)
            for table, records in rows.items():
                rng.shuffle(records)
                bindings = ",".join("?" for _ in records[0])
                db.executemany(f"INSERT INTO {table} VALUES ({bindings})", records)
    finally:
        db.close()
    rng.shuffle(cases)
    return cases

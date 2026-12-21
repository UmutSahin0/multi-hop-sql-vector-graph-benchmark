"""Build a fictional wire manufacturer's operating records and blind questions."""

import json
import random
import sqlite3
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

from forms import audit, contract

HERE = Path(__file__).resolve().parent
# Complaint, independent technician description, commercial category.
FAULTS = [
    (
        "the cable gets too hot to touch",
        "the insulation temperature climbs under load",
        "Thermal overload",
    ),
    (
        "power cuts out whenever the unit moves",
        "continuity fails during the flex test",
        "Intermittent connection",
    ),
    (
        "the outside of the cable is cracking",
        "longitudinal fractures run along the jacket",
        "Sheath splitting",
    ),
    (
        "the far end receives too little voltage",
        "the measured potential falls along the run",
        "Voltage loss",
    ),
]
VARIANTS = {
    "Thermal overload": (
        [
            "the lead warms up within minutes",
            "our cable feels unusually hot",
            "the jacket is scorching our gloves",
        ],
        [
            "the surface ran above the rated temperature",
            "the outer sleeve overheated during the endurance run",
            "we measured excess heat under steady current",
        ],
    ),
    "Intermittent connection": (
        [
            "the lights flicker if the cable bends",
            "the machine stops and starts when we wiggle the lead",
            "the circuit goes dead every time we shift the cabinet",
        ],
        [
            "the connection opens briefly when bent",
            "the circuit breaks intermittently under movement",
            "the meter lost continuity as we moved the drum",
        ],
    ),
    "Sheath splitting": (
        [
            "the outer sleeve has opened along its length",
            "the jacket is coming apart",
            "there are long splits on the outside of the lead",
        ],
        [
            "the cover has a visible seam fracture",
            "the insulation has a lengthwise tear",
            "the surface shows cracks along the cable axis",
        ],
    ),
    "Voltage loss": (
        [
            "the meter reads low at the other end",
            "we get fewer volts at the load than at the supply",
            "the output voltage sags under load",
        ],
        [
            "the end-to-end voltage drop exceeded the limit",
            "the receiving terminal measured below nominal voltage",
            "the line lost too many volts under load",
        ],
    ),
}
STAGES = [
    "Final rewind",
    "Package winding",
    "Print and mark",
    "Outer jacketing",
    "Bedding",
    "Screen winding",
    "Core assembly",
    "Insulation",
    "Conductor sizing",
    "Bunching",
    "Annealing",
    "Fine drawing",
    "Intermediate drawing",
    "Rod breakdown",
]
ITEMS = [
    "marked cable",
    "jacketed cable",
    "bedded cable",
    "screened cable",
    "assembled cores",
    "insulated cores",
    "sized conductor",
    "bunched wire",
    "annealed wire",
    "fine wire",
    "intermediate wire",
    "drawn wire",
    "rough wire",
    "copper rod",
]
PLACES = [
    "Arden",
    "Bellford",
    "Carlen",
    "Dales",
    "Endwell",
    "Felton",
    "Glenmoor",
    "Hartwick",
    "Ingle",
    "Junction",
    "Kirby",
    "Longford",
    "Merton",
    "Norford",
    "Oakvale",
    "Portwell",
    "Quarry",
    "Ridge",
    "Seabury",
    "Tilton",
    "Upland",
    "Vale",
    "Weston",
    "Yarrow",
]
TYPES = [
    "Conductors",
    "Cableworks",
    "Metals",
    "Rod Mill",
    "Copper",
    "Drawn Wire",
    "Materials",
    "Spooling",
]
PROMPTS = [
    (
        "Which technician handled the reported problem on {t}?",
        "Who attended to the customer's complaint under {t}?",
    ),
    (
        "What was the tracking reference for the shipment affected by {t}?",
        "Which consignment tracking code belongs to the fault reported in {t}?",
    ),
    (
        "Which line finished the affected reel in {t}?",
        "Where was the final production run for the complaint in {t} completed? Give the line code.",
    ),
    (
        "What mill heat number is implicated in {t}?",
        "Which upstream mill heat should we quarantine for the complaint in {t}?",
    ),
    (
        "What did we pay per kilogram for the affected input in {t}? Give USD.",
        "For {t}, what was the purchase price in USD per kg of the implicated material?",
    ),
    (
        "Which supplier dispatch site should receive the quality notice for {t}?",
        "For {t}, identify the dispatch location of the supplier responsible for the affected input.",
    ),
    (
        "For {t}, what credit in USD could we claim if the supplier defect is confirmed? Identify the supplier and amount.",
        "Assuming the reported defect in {t} is confirmed, which supplier owes us a credit and how much in USD?",
        "We need to provision a supplier claim for {t}. If confirmed, who owes the credit and what is its value in USD?",
    ),
]


class Factory:
    def __init__(self):
        self.r = random.Random(371094)
        self.used = set()
        self.prose = random.Random(4112)
        self.tables = defaultdict(list)
        self.vendors = defaultdict(list)
        self.questions = []
        self.keys = {}

    def code(self, prefix):
        while True:
            k = f"{prefix}-{self.r.randrange(100000, 1000000)}"
            if k not in self.used:
                self.used.add(k)
                return k

    def add(self, table, *row):
        self.tables[table].append(row)

    def suppliers(self):
        names = [f"{p} {t}" for p in PLACES for t in TYPES]
        self.r.shuffle(names)
        for split, n in [("dev", 24), ("test", 96)]:
            for _ in range(n):
                vendor, ref, review = self.code("VN"), self.code("AG"), self.code("AU")
                name = names.pop()
                site = f"{self.r.choice(PLACES)} depot {self.r.randint(1, 98)}"
                rates = [(f[2], self.r.randint(4, 23), self.r.randrange(250, 2350, 25)) for f in FAULTS]
                self.r.shuffle(rates)
                self.add("agreements", ref, "2025-01-01", "2026-12-31", contract(ref, name, rates))
                self.add("suppliers", vendor, name, site, ref)
                day = f"2025-{self.r.randint(1, 8):02}-{self.r.randint(1, 28):02}"
                self.add(
                    "supplier_audits",
                    review,
                    vendor,
                    day,
                    audit(review, name, day, self.r.randint(80, 99), self.r),
                )
                self.vendors[split].append((vendor, name, site, ref, {k: (v, c) for k, v, c in rates}))

    def incoming(self, split, steps, day):
        r = self.r
        vendor, name, site, ref, rates = r.choice(self.vendors[split])
        po, rec, heat = self.code("PO"), self.code("GR"), self.code("HT")
        kg = r.randrange(600, 1700, 10)
        price = r.randint(710, 1590)
        item = ITEMS[steps - 1]
        self.add("purchase_orders", po, vendor, day(-50), item, price)
        check = r.choice(
            [
                "No impact marks on flanges.",
                "Scale reading repeated after a tare adjustment.",
                "Outer wrap replaced at the weighbridge.",
                "Certificate filed with the second shift.",
            ]
        )
        self.add(
            "receipts",
            rec,
            po,
            day(-36),
            heat,
            kg,
            f"Dock {r.randint(1, 12)} checked {item} from heat {heat}. {check} Sample retained in rack {r.randint(2, 199)}.",
        )
        return {
            "rec": rec,
            "po": po,
            "heat": heat,
            "kg": kg,
            "price": price,
            "vendor": vendor,
            "name": name,
            "site": site,
            "ref": ref,
            "rates": rates,
            "lots": [],
            "branches": 0,
        }

    def production(self, split, count, steps, mode, day, avoid=None):
        r = self.r
        streams = [self.incoming(split, steps, day) for _ in range(count)]
        # Two paired runs share incoming stock. Each takes half from each feed.
        # Both incoming reels are real postings. Only the written trace identifies the suspect.
        for i in reversed(range(steps)):
            prev = [s["lots"][-1] if s["lots"] else None for s in streams]
            pairs = list(range(count))
            r.shuffle(pairs)
            for a, b in zip(pairs[::2], pairs[1::2], strict=True):
                dual = mode == 2 or (mode == 1 and i % 2 == 0)
                for j, other in ((a, b), (b, a)):
                    s = streams[j]
                    lot = self.code("WO")
                    line = f"LN-{i + 1:02}-{r.choice(PLACES[:8])}-{r.randint(1, 6)}"
                    if not i and avoid and line == avoid[j]["line"]:
                        line = line[:-1] + str(int(line[-1]) % 6 + 1)
                    issue = [j, other] if dual else [j]
                    r.shuffle(issue)
                    for slot, k in enumerate(issue):
                        self.add(
                            "material_issues",
                            lot,
                            "AB"[slot],
                            300 // len(issue),
                            prev[k],
                            None if prev[k] else streams[k]["rec"],
                        )
                    log = r.choice(
                        [
                            "Spool tension stayed within tolerance.",
                            "Retained samples were sealed at handover.",
                            "The team changed the guide before releasing the reel.",
                            "The operator checked the counter against the packing slip.",
                        ]
                    )
                    log += f" Meter check at {self.prose.randint(5, 95)} m, reference spool {self.prose.randint(10, 99)}."
                    if dual:
                        fail = "AB"[issue.index(j)]
                        ok = "AB"[1 - issue.index(j)]
                        log += " " + r.choice(
                            [
                                f"The witness mark follows feed {fail}. Feed {ok} passed the repeat check.",
                                f"Feed {ok} ran clean. We reproduced the anomaly only on feed {fail}.",
                                f"After isolating feed {fail} the irregularity disappeared. Feed {ok} remained online.",
                                f"We ruled out feed {ok}. The suspect reel was on feed {fail}.",
                                f"The retained sample from feed {ok} was clear. Only feed {fail} showed the same trace.",
                            ]
                        )
                        s["branches"] += 1
                    else:
                        log += " One reel supplied the entire run."
                    self.add(
                        "work_orders",
                        lot,
                        STAGES[i],
                        day(-18 - i),
                        line,
                        f"{lot} / {STAGES[i]} on {line}. {log}",
                    )
                    s["lots"].append(lot)
                    s["line"] = line
        return streams

    def case(self, split, h, streams, day):
        r = self.r
        ticket, acct = self.code("CS"), self.code("AC")
        city = r.choice(PLACES)
        self.add(
            "customers",
            acct,
            f"{city} {r.choice(['Rail', 'Controls', 'Automation', 'Fixtures', 'Instruments'])} {r.randrange(10, 999)}",
            city,
        )
        faults = r.sample(FAULTS, 2)
        symptom, _, category = faults[0]
        if split == "test":
            symptom = self.prose.choice(VARIANTS[category][0])
        products = r.sample(
            [
                "motor harness",
                "power lead",
                "control cable",
                "cabinet loom",
                "pump wiring",
                "servo lead",
            ],
            2,
        )
        self.add(
            "tickets",
            ticket,
            acct,
            day(0),
            r.choice(
                [
                    f"Our installer at bay {self.prose.randint(1, 50)} says {symptom}. Can you check the delivery to {city}?",
                    f"After {self.prose.randint(1, 12)} hours in {city} we noticed {symptom}. Please investigate.",
                    f"We have two reels in {city}, building {self.prose.randint(1, 50)}. On one of them {symptom}. Please send someone.",
                ]
            ),
        )
        self.add(
            "correspondence",
            self.code("EM"),
            ticket,
            day(1),
            "dispatch",
            f"We booked a visit in {city} for {day(2)}. Keep both packing slips at reception. Please attach any photos to {ticket}.",
        )
        self.add(
            "correspondence",
            self.code("EM"),
            ticket,
            day(4),
            "quality",
            f"For {ticket}, store the retained ends separately. Return the drums through bay {r.randrange(1, 25)} after the review.",
        )
        for i, s in enumerate(streams):
            so, dispatch, track, visit = (
                self.code("SO"),
                self.code("DN"),
                self.code("TR"),
                self.code("FV"),
            )
            engineer = f"{r.choice(['Fran', 'Ivo', 'Mei', 'Alex', 'Priya', 'Nora', 'Liam', 'Eli', 'Kai', 'Sam'])} {r.choice(PLACES)}"
            if i and engineer == streams[0]["engineer"]:
                engineer = "Pat " + city
            self.add("sales_orders", so, acct, day(-56), products[i])
            self.add(
                "deliveries",
                dispatch,
                so,
                s["lots"][-1],
                day(-8),
                r.choice(["Trent Freight", "Delta Road", "Lark Haulage"]),
                track,
            )
            self.add("invoices", self.code("IV"), so, day(-7), r.randint(650000, 1100000))
            finding = faults[i][1] if split == "dev" else self.prose.choice(VARIANTS[faults[i][2]][1])
            self.add(
                "field_visits",
                visit,
                ticket,
                dispatch,
                day(2),
                engineer,
                f"Inspection of the {products[i]} at {city}. We verified that {finding}. "
                + r.choice(
                    [
                        "Kept the sample for the lab.",
                        "Photographs sent to the plant.",
                        "Asked the site to set the reel aside.",
                    ]
                ),
            )
            s.update(visit=visit, dispatch=dispatch, track=track, engineer=engineer)
        s = streams[0]
        path = [
            ticket,
            s["visit"],
            s["dispatch"],
            *reversed(s["lots"]),
            s["rec"],
            s["po"],
            s["vendor"],
            s["ref"],
        ][: h + 1]
        rate, cap = s["rates"][category]
        credit = min(cap * 100, (s["kg"] * s["price"] * rate + 50) // 100)
        answer = [
            s["engineer"],
            s["track"],
            s["line"],
            s["heat"],
            f"{s['price'] / 100:.2f}",
            s["site"],
            {"supplier": s["name"], "usd": f"{credit / 100:.2f}"},
        ][min(h, 7) - 1]
        q = self.code("Q")
        self.questions.append({"id": q, "question": r.choice(PROMPTS[min(h, 7) - 1]).format(t=ticket)})
        self.keys[q] = {
            "split": split,
            "hops": h,
            "semantic_steps": 1 + (s["branches"] if h >= 4 else 0) + int(h >= 7),
            "path": path,
            "answer": answer,
        }

    def generate(self):
        self.suppliers()
        for h in range(1, 21):
            for split, count in [("dev", 2), ("test", 8)]:
                for mode in range(3):
                    start = date(2026, 3, 1) + timedelta(days=self.r.randrange(195))

                    def day(delta, base=start):
                        return (base + timedelta(days=delta)).isoformat()

                    steps = max(1, h - 6) if h >= 4 else self.r.randint(2, 12)
                    main = self.production(split, count, steps, mode, day)
                    alternatives = self.production(split, count, steps, mode, day, main)
                    for first, other in zip(main, alternatives, strict=True):
                        self.case(split, h, [first, other], day)
        self.r.shuffle(self.questions)

    def write(self, out):
        out.mkdir(parents=True, exist_ok=True)
        if any(out.iterdir()):
            raise FileExistsError("Choose a new directory")
        db = sqlite3.connect(out / "erp.sqlite")
        db.executescript((HERE / "schema.sql").read_text(encoding="utf8"))
        db.execute("PRAGMA defer_foreign_keys=ON")
        for table, rows in self.tables.items():
            self.r.shuffle(rows)
            marks = ",".join("?" for _ in rows[0])
            db.executemany(f"INSERT INTO {table} VALUES ({marks})", rows)
        db.commit()
        db.close()
        (out / "questions.json").write_text(json.dumps(self.questions, indent=2) + "\n", encoding="utf8")
        (out / "key.json").write_text(
            json.dumps(self.keys, indent=2, sort_keys=True) + "\n", encoding="utf8"
        )
        print({k: len(v) for k, v in self.tables.items()})

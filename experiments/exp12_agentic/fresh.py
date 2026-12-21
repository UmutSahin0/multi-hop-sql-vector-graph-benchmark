"""Generate isolated, paired credit claims. No table except the original ERP schema."""

import itertools
import random
import sys
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent / "exp11_erp"))
from build import ITEMS, PLACES, STAGES, TYPES, Factory
from forms import contract


def embed(folder):
    from derive import embed as build_index

    build_index(folder)


# The first pair of expressions is reserved for development.
PHRASES = {
    "Thermal overload": [
        ("the lead is very hot", "surface temperature crossed the allowance"),
        (
            "the cord becomes too warm to hold in normal use",
            "the conductor overheated at nominal current",
        ),
        (
            "we smelled hot plastic while the machine was running",
            "the cable exceeded its thermal rating",
        ),
    ],
    "Intermittent connection": [
        ("moving the lead interrupts power", "the circuit opens under flexion"),
        (
            "the indicator goes dark briefly when the cord moves",
            "bending the assembly interrupts continuity",
        ),
        ("our machine loses power for a second on each turn", "motion caused momentary open circuits"),
    ],
    "Sheath splitting": [
        ("we found a crack in the cover", "the jacket has fractured"),
        ("the outer covering is coming apart lengthwise", "a split runs along the outer insulation"),
        ("the jacket tore near the middle of the roll", "the cover has a longitudinal fissure"),
    ],
    "Voltage loss": [
        ("voltage is low at the machine", "line drop exceeds the specification"),
        (
            "we measured fewer volts at the far end than at the panel",
            "the receiver voltage was below the rated value",
        ),
        (
            "the voltage sags at the equipment terminals",
            "the measured drop in potential across the cable is excessive",
        ),
    ],
}
QUERIES = [
    "For case {ticket}, if the reported supplier defect is confirmed, who owes the credit and how much is due in USD?",
    "We are reviewing {ticket}. Assuming supplier liability is confirmed, identify the supplier and calculate our credit in USD.",
    "Which supplier should we approach for {ticket} and what USD credit would be due if the defect is confirmed?",
]
LOGS = [
    "The anomaly followed reel {bad} during the swap. The sample from {ok} passed.",
    "Feed {ok} was cleared on repeat testing. Only feed {bad} reproduced the fault.",
    "Changing {ok} made no difference. After replacing {bad}, the defect disappeared.",
    "With {bad} disconnected the line ran normally. Restoring it brought the fault back. No issue on {ok}.",
]
DEPTHS = (10, 20)
FORKS = (0, 3)


class Claims(Factory):
    def __init__(self, seed, split):
        super().__init__()
        self.r = random.Random(f"plant-{seed}")
        self.prose = random.Random(f"phrases-{seed}")
        self.split = split
        self.names = [f"{a} {b} {c}" for a, b, c in itertools.product(PLACES, PLACES, TYPES)]
        self.r.shuffle(self.names)

    def supply(self, depth, day, capped):
        r = self.r
        name = self.names.pop()
        po, receipt, vendor, ref = [self.code(k) for k in ("PO", "GR", "VN", "AG")]
        kg = r.randrange(600, 1700, 10)
        price = r.randint(710, 1590)
        rates = []
        for cat, rate in zip(PHRASES, r.sample(range(5, 24), 4), strict=True):
            gross = kg * price * rate // 10000
            cap = r.randint(gross // 2, gross - 1) if capped else r.randint(gross + 1, gross * 2)
            rates.append((cat, rate, cap))
        r.shuffle(rates)
        self.add("agreements", ref, "2025-01-01", "2026-12-31", contract(ref, name, rates))
        self.add("suppliers", vendor, name, r.choice(PLACES) + " depot", ref)
        self.add("purchase_orders", po, vendor, day(-50), ITEMS[depth - 1], price)
        heat = self.code("HT")
        self.add(
            "receipts",
            receipt,
            po,
            day(-36),
            heat,
            kg,
            f"Heat {heat} inspected at dock {r.randint(1, 12)}. Sample retained.",
        )
        return [receipt, po, vendor, ref], (kg, price, name, {k: (v, c) for k, v, c in rates})

    def tree(self, i, depth, cuts, day, capped):
        if i == depth:
            return self.supply(depth, day, capped)
        lot = self.code("WO")
        dual = i in cuts
        bad = self.r.choice("AB") if dual else "A"
        log = (
            self.prose.choice(LOGS[:1] if self.split == "dev" else LOGS[1:]).format(
                bad=bad, ok="A" if bad == "B" else "B"
            )
            if dual
            else "Single input. Sample saved for the next inspection."
        )
        self.add("work_orders", lot, STAGES[i], day(-18 - i), self.code("LN"), f"{STAGES[i]}. {log}")
        for slot in "AB" if dual else "A":
            path, terms = self.tree(i + 1, depth, cuts, day, capped)
            raw = i + 1 == depth
            self.add(
                "material_issues",
                lot,
                slot,
                150 if dual else 300,
                None if raw else path[0],
                path[0] if raw else None,
            )
            if slot == bad:
                selected = [lot, *path], terms
        return selected

    def block(self, index, cat, capped):
        r = self.r
        categories = [cat, r.choice([x for x in PHRASES if x != cat])]
        r.shuffle(categories)
        wording = {
            c: self.prose.choice(PHRASES[c][:1] if self.split == "dev" else PHRASES[c][1:])
            for c in categories
        }
        template = self.prose.choice(QUERIES[:1] if self.split == "dev" else QUERIES[1:])
        start = date(2026, 3, 1) + timedelta(days=r.randrange(190))

        def day(delta):
            return (start + timedelta(days=delta)).isoformat()

        for hops, forks in itertools.product(DEPTHS, FORKS):
            steps = hops - 6
            cuts = set(r.sample(range(steps), forks))
            ticket, acct = self.code("CS"), self.code("AC")
            self.add("customers", acct, self.code("Works"), r.choice(PLACES))
            self.add(
                "tickets",
                ticket,
                acct,
                day(0),
                f"At the last installation {wording[cat][0]}. Please investigate.",
            )
            self.add(
                "correspondence",
                self.code("EM"),
                ticket,
                day(1),
                "service",
                "Two deliveries on site. Both samples are available for testing.",
            )
            for c in categories:
                so, dn, visit = self.code("SO"), self.code("DN"), self.code("FV")
                path, terms = self.tree(0, steps, cuts, day, capped)
                self.add("sales_orders", so, acct, day(-56), "industrial cable")
                self.add("deliveries", dn, so, path[0], day(-8), "Delta Road", self.code("TR"))
                self.add("invoices", self.code("IV"), so, day(-7), r.randrange(200000, 500000))
                self.add(
                    "field_visits",
                    visit,
                    ticket,
                    dn,
                    day(2),
                    self.code("ENG"),
                    f"Bench test of returned sample confirmed that {wording[c][1]}.",
                )
                if c == cat:
                    gold = [ticket, visit, dn, *path]
                    kg, price, name, rates = terms
                    rate, cap = rates[cat]
                    amount = min((kg * price * rate + 50) // 100, cap * 100)
            q = self.code("Q")
            self.questions.append({"id": q, "question": template.format(ticket=ticket)})
            self.keys[q] = {
                "split": self.split,
                "hops": hops,
                "forks": forks,
                "block": index,
                "category": cat,
                "semantic_steps": forks + 2,
                "path": gold,
                "answer": {"supplier": name, "usd": f"{amount // 100}.{amount % 100:02}"},
            }

    def generate_blocks(self, n):
        strata = list(itertools.product(PHRASES, [True, False])) * (n // 8)
        if len(strata) != n:
            raise ValueError("Use complete strata")
        self.r.shuffle(strata)
        for i, (category, capped) in enumerate(strata):
            self.block(i, category, capped)
        self.r.shuffle(self.questions)


def build(folder, seed, split):
    plant = Claims(seed, split)
    plant.generate_blocks(8 if split == "dev" else 120)
    plant.write(folder)
    (folder / "seed.txt").write_text(str(seed), encoding="utf8")


if __name__ == "__main__":
    build(HERE / "runs" / "dev", 158467, "dev")

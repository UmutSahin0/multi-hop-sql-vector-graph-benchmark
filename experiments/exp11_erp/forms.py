"""Original fictional supply forms with machine-readable text."""

from io import BytesIO
from textwrap import wrap

from reportlab.lib.colors import HexColor
from reportlab.pdfgen import canvas

INK = "#112D43"
MUTED = "#465C6D"
TEAL = "#006D67"
PAPER = "#E9F3F1"


def document(ref, name, heading, issue, sections, table, closing):
    data = BytesIO()
    pdf = canvas.Canvas(data, pagesize=(595, 842), invariant=1, pageCompression=1)
    pdf.setTitle(f"{ref} | {heading}")
    pdf.setAuthor("Calder Wire Works / synthetic archive")

    def label(x, y, text, size=10, color=INK, bold=False):
        font = "Helvetica-Bold" if bold else "Helvetica"
        assert pdf.stringWidth(text, font, size) <= 553 - x, text
        pdf.setFont(font, size)
        pdf.setFillColor(HexColor(color))
        pdf.drawString(x, y, text)

    def band(y, h, color):
        pdf.setFillColor(HexColor(color))
        pdf.rect(42, y, 511, h, stroke=0, fill=1)

    def paragraph(y, body):
        for line in wrap(body, 88):
            label(42, y, line, 11)
            y -= 16
        return y

    band(789, 5, TEAL)
    label(42, 763, "CALDER   /   WIRE WORKS", 12, TEAL, True)
    label(430, 763, ref, 11, INK, True)
    label(42, 710, heading, 26, INK, True)
    label(42, 683, name, 14, TEAL, True)
    label(42, 660, issue, 10, MUTED)
    y = 611
    for title, body in sections:
        label(42, y, title, 12, INK, True)
        y = paragraph(y - 21, body) - 19
    y -= 4
    for i, row in enumerate(table):
        band(y - 8, 32, INK if not i else PAPER if i % 2 else "#F6F8FA")
        for x, value in zip((52, 310, 430), row, strict=True):
            label(x, y + 3, value, 10, "#FFFFFF" if not i else INK, not i)
        y -= 33
    y -= 22
    label(42, y, closing[0], 12, INK, True)
    assert paragraph(y - 21, closing[1]) > 82
    band(69, 1, "#BDD0D3")
    label(42, 48, "Fictional procurement archive     /     Training data only", 9, MUTED)
    label(490, 48, "1   /   1", 9, MUTED)
    pdf.showPage()
    pdf.save()
    return data.getvalue()


def contract(ref, name, rates):
    return document(
        ref,
        name,
        "Supplier credit schedule",
        "Supply agreement   /   01 Jan 2025 - 31 Dec 2026",
        [
            (
                "01    Scope",
                "This schedule covers copper feedstock supplied to Calder Wire Works. The buyer may file one credit request per affected receipt after a supplier defect has been confirmed.",
            ),
            (
                "02    Calculation",
                "Multiply the full received weight in kg by the purchase price per kg. Apply the rate for the confirmed field symptom. Round to the nearest cent, half up, then apply the per-receipt limit. Exclude freight and taxes.",
            ),
        ],
        [("Confirmed field symptom", "Credit rate", "Limit (USD)")]
        + [(name, f"{rate}%", f"{cap}.00") for name, rate, cap in rates],
        (
            "03    Filing",
            "Attach the field report, production trace and receiving record. Routine audit observations alone do not establish eligibility. Submit the claim to the purchasing office within 30 days of confirmation.",
        ),
    )


def audit(ref, name, date, score, rng):
    return document(
        ref,
        name,
        "Incoming material audit",
        f"Supplier assurance   /   {date}",
        [
            (
                "01    Sampling",
                f"Review team {rng.randint(21, 95)} examined {rng.randint(8, 24)} sealed reels and compared their release certificates with the receiving ledger. The review covered handling and identification at dispatch.",
            ),
            (
                "02    Findings",
                rng.choice(
                    [
                        "Two reel labels were difficult to scan under direct lighting. The dispatch team printed replacements before handover.",
                        "Outer wraps were intact on arrival. The final weigh ticket was filed after the vehicle left the loading bay.",
                        "A torn corner guard was replaced at dispatch. The receiving team found no corresponding marks on the conductor.",
                    ]
                ),
            ),
        ],
        [
            ("Control", "Score / 100", "Review"),
            ("Traceability", str(score), "Recorded"),
            ("Packaging", str(rng.randint(81, 99)), "Recorded"),
            ("Documentation", str(rng.randint(80, 99)), "Recorded"),
        ],
        (
            "03    Follow-up",
            "Check the next shipment against the retained photographs. Send any exceptions to the receiving supervisor before releasing the material to production.",
        ),
    )

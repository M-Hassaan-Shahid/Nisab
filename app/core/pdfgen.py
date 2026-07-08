"""PDF export of a Zakat calculation breakdown."""
import io
from datetime import date

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

from app.core.rules import ZakatResult

INK = colors.HexColor("#1c3a2e")
ACCENT = colors.HexColor("#b8860b")
MUTED = colors.HexColor("#5f6f66")


def build_pdf(result: ZakatResult, currency: str = "PKR") -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4
    x = 22 * mm
    y = height - 28 * mm

    def money(v: float) -> str:
        return f"{currency} {v:,.2f}"

    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 22)
    c.drawString(x, y, "Zakat Calculation")
    c.setFont("Helvetica", 10)
    c.setFillColor(MUTED)
    c.drawString(x, y - 7 * mm, f"Prepared {date.today().isoformat()} — nisab.example")
    y -= 20 * mm

    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 12)
    c.drawString(x, y, "Zakatable assets")
    y -= 8 * mm
    c.setFont("Helvetica", 10)
    for li in result.line_items:
        c.setFillColor(INK)
        c.drawString(x, y, li.label)
        c.drawRightString(width - x, y, money(li.amount))
        if li.detail:
            y -= 4.5 * mm
            c.setFillColor(MUTED)
            c.setFont("Helvetica", 8)
            c.drawString(x + 4 * mm, y, li.detail)
            c.setFont("Helvetica", 10)
        y -= 6.5 * mm

    c.setStrokeColor(MUTED)
    c.line(x, y + 2 * mm, width - x, y + 2 * mm)
    y -= 4 * mm

    rows = [
        ("Gross assets", money(result.gross_assets)),
        ("Less: debts due within the year", f"− {money(result.liabilities)}"),
        ("Net zakatable wealth", money(result.net_wealth)),
        (
            f"Nisab threshold ({result.nisab_standard} standard)",
            money(result.nisab_threshold),
        ),
    ]
    for label, value in rows:
        c.setFillColor(INK)
        c.drawString(x, y, label)
        c.drawRightString(width - x, y, value)
        y -= 6.5 * mm

    y -= 4 * mm
    c.setFont("Helvetica-Bold", 14)
    if result.meets_nisab:
        c.setFillColor(ACCENT)
        c.drawString(x, y, "Zakat due (2.5%)")
        c.drawRightString(width - x, y, money(result.zakat_due))
    else:
        c.setFillColor(MUTED)
        c.drawString(x, y, "Below nisab — no Zakat due this year")
    y -= 14 * mm

    c.setFont("Helvetica-Oblique", 8)
    c.setFillColor(MUTED)
    for line in (
        f"Rates used: gold {result.rates.gold_per_gram:,.2f}/g, "
        f"silver {result.rates.silver_per_gram:,.2f}/g ({currency}).",
        "Nisab: 87.48g gold / 612.36g silver; rate 2.5% of net zakatable wealth.",
        "This is a calculation aid. For unusual situations, consult a qualified scholar.",
    ):
        c.drawString(x, y, line)
        y -= 4.5 * mm

    c.showPage()
    c.save()
    return buf.getvalue()

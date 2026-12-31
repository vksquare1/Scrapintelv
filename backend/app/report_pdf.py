"""The submitted report as a PDF. Headings are English; the text is what the inspector wrote."""

import re
from pathlib import Path

from fpdf import FPDF, XPos, YPos

from . import photos
from .config import Settings
from .models import Booking

FONTS = Path(__file__).parent / "fonts"
MARGIN = 18
PHOTO_HEIGHT = 105
VERDICTS = {
    "conforms": "Conforms to the agreed specification",
    "variance": "Variance found",
    "inconclusive": "Inconclusive",
}
LIMITS = (
    "This report records a sample-based inspection at the stated place and time. It is not a guarantee for "
    "the entire shipment, a laboratory certificate or a statutory pre-shipment inspection certificate (PSIC)."
)


# Hindi, together with the punctuation around it, or anything else.
SCRIPTS = re.compile(r"[\u0900-\u097f][\u0900-\u097f\u200c\u200d\s.,;:!?()-]*|[^\u0900-\u097f]+")


class _Document(FPDF):
    def footer(self):
        self.set_xy(MARGIN, -14)
        self.set_font("Noto", size=8)
        self.set_text_color(96, 116, 133)
        self.cell(self.w - 2 * MARGIN, 8, f"ScrapIntel · Page {self.page_no()} of {{nb}}", align="C")


def tonnes(kilograms: int) -> str:
    return f"{kilograms / 1000:,.3f}".rstrip("0").rstrip(".") + " t"


def build(settings: Settings, booking: Booking) -> bytes:
    report, lot = booking.report, booking.lot
    pdf = _Document(format="A4")
    pdf.add_font("Noto", "", FONTS / "NotoSans-Regular.ttf")
    pdf.add_font("Noto", "B", FONTS / "NotoSans-Bold.ttf")
    pdf.add_font("Devanagari", "", FONTS / "NotoSansDevanagari-Regular.ttf")
    pdf.set_text_shaping(True)  # Hindi letters join and reorder.
    pdf.set_title(f"Inspection report {booking.id}")
    pdf.set_creation_date(report.submitted_at)
    pdf.set_margin(MARGIN)
    pdf.set_auto_page_break(True, 20)
    pdf.add_page()

    def heading(text: str, size: int = 13) -> None:
        pdf.set_font("Noto", "B", size)
        pdf.set_text_color(16, 40, 59)
        pdf.multi_cell(0, size * 0.55, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(1.5)

    def fact(label: str, value: str) -> None:
        pdf.set_font("Noto", "B", 9)
        pdf.set_text_color(96, 116, 133)
        pdf.cell(42, 5.5, label)
        pdf.set_text_color(23, 42, 56)
        pdf.set_left_margin(pdf.get_x())  # Wrapped lines start below the value, not the label.
        # Not set_fallback_fonts: fpdf2 2.9.0 garbles the lines after one that starts in the fallback font.
        for run in SCRIPTS.findall(value):
            pdf.set_font("Devanagari" if "\u0900" <= run[0] <= "\u097f" else "Noto", "", 10.5)
            first_word = pdf.get_string_width(run.split(maxsplit=1)[0]) if run.strip() else 0
            room = pdf.w - pdf.r_margin - pdf.get_x() - 2 * pdf.c_margin
            if first_word > room and pdf.get_x() > pdf.l_margin:  # `write` would split the word.
                pdf.ln(5.5)
            pdf.write(5.5, run)
        pdf.set_left_margin(MARGIN)
        pdf.ln(7)

    heading("Inspection report", 20)
    fact("Report number", booking.id)
    fact("Submitted", f"{report.submitted_at:%d.%m.%Y %H:%M} UTC")
    fact("Result", VERDICTS[report.verdict])
    pdf.ln(2)

    heading("Visit")
    for label, person in (
        ("Buyer", booking.buyer), ("Seller", booking.seller), ("Inspector", booking.inspector),
    ):  # fmt: skip
        fact(label, f"{person.organisation.name}, {person.organisation.city}")
    fact("Date", f"{booking.visit_date:%d.%m.%Y}")
    fact("Site", booking.site)
    fact("Agreed scope", booking.scope)
    pdf.ln(2)

    heading("Declared by the seller")
    fact("Material", f"{lot.get('metal_name', lot['metal'])} (HS {lot['hs']}), {lot['grade']}")
    fact("Quantity", tonnes(lot["quantity_kg"]))
    fact("Specification", lot["spec"])
    pdf.ln(2)

    heading("Observed by the inspector")
    fact("Condition", report.observed)
    fact("Quantity", tonnes(report.quantity_kg))
    fact("Contamination", report.contamination)
    fact("Method", report.method)
    fact("Findings", report.findings)
    fact("Limits of this report", LIMITS)

    for number, link in enumerate(report.photos, 1):
        path = photos.path_of(settings, link.photo_id)
        if pdf.will_page_break(PHOTO_HEIGHT + 10):  # Keep the title and its photo together.
            pdf.add_page()
        heading(f"Photo {number}")
        pdf.image(path, w=pdf.epw, h=PHOTO_HEIGHT, keep_aspect_ratio=True)
        pdf.ln(5)
    return bytes(pdf.output())
